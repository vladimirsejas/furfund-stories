import json
import re
from pathlib import Path
from urllib.parse import quote

import pytest
from sqlmodel import select

from app.config import settings
from app.database import get_session
from app.i18n import LANGUAGES, TRANSLATIONS
from app.main import PROOF_KINDS, app, ordered_proof_kinds
from app.models import Animal, AuditEvent, Organization, OrganizationProof, Story, StoryUpdate
from app.security import make_session_token

ROOT = Path(__file__).resolve().parents[1]
FORBIDDEN = re.compile(r"verificad|garantid|\boficial|\bverified|\bofficial|vérifié|officiel|verifiziert|offiziell|conferid", re.I)
GOOD = {"kind": "press", "label": "Local news", "url": "https://news.example.org/rescue", "note": "A story about us."}


def db():
    return next(app.dependency_overrides[get_session]())


def make_org(email, slug, **extra):
    s = db()
    o = Organization(slug=slug, name=slug.title(), legal_name=slug, city="City", country="Country", email=email,
                     password_hash="x", status="approved", registration_number="1", **extra)
    s.add(o); s.commit(); s.refresh(o)
    a = Animal(organization_id=o.id, slug=f"{slug}-a", name="Rex", species="Dog"); s.add(a); s.commit(); s.refresh(a)
    s.add(Story(organization_id=o.id, animal_id=a.id, slug=f"{slug}-story", title="Rex", body="Fictional.", published=True)); s.commit()
    oid = o.id
    s.close()
    return oid


def login(client, oid):
    client.cookies.set("furfund_session", make_session_token(oid))
    page = client.get("/admin")
    token = re.search(r'name="csrf_token" value="([^"]+)"', page.text).group(1)
    return token


def proofs(oid=None):
    s = db()
    try:
        q = select(OrganizationProof)
        return s.exec(q).all() if oid is None else s.exec(q.where(OrganizationProof.organization_id == oid)).all()
    finally:
        s.close()


def test_add_edit_remove_proof_with_audit_and_hard_delete(client):
    oid = make_org("a@example.org", "alpha")
    tok = login(client, oid)
    assert client.post("/admin/proofs", data={**GOOD, "csrf_token": tok}).status_code == 303
    [p] = proofs(oid)
    assert (p.kind, p.label, p.url) == ("press", "Local news", "https://news.example.org/rescue") and p.created_at
    assert client.post(f"/admin/proofs/{p.id}", data={**GOOD, "label": "Renamed", "csrf_token": tok}).status_code == 303
    assert proofs(oid)[0].label == "Renamed"
    assert client.post(f"/admin/proofs/{p.id}/delete", data={"csrf_token": tok}).status_code == 303
    assert proofs(oid) == []  # really gone
    s = db()
    actions = [e.action for e in s.exec(select(AuditEvent).where(AuditEvent.organization_id == oid)).all()]
    s.close()
    assert {"proof_added", "proof_edited", "proof_removed"} <= set(actions)


def test_limit_of_eight_proofs(client):
    oid = make_org("a@example.org", "alpha")
    tok = login(client, oid)
    for i in range(8):
        assert client.post("/admin/proofs", data={**GOOD, "label": f"L{i}", "csrf_token": tok}).status_code == 303
    assert client.post("/admin/proofs", data={**GOOD, "csrf_token": tok}).status_code == 400
    assert len(proofs(oid)) == 8


@pytest.mark.parametrize("field,value", [
    ("url", "http://news.example.org"), ("url", "ftp://x.example.org"), ("url", "javascript:alert(1)"), ("url", "https://a b.example"),
    ("url", "https://bit.ly/abc"), ("url", "https://www.tinyurl.com/x"), ("url", "https://t.co/x"),
    ("url", "https://x.example.org/" + "a" * 300), ("label", ""), ("label", "x" * 81), ("note", "y" * 201), ("kind", "nope"),
])
def test_invalid_proofs_are_refused(client, field, value):
    oid = make_org("a@example.org", "alpha")
    tok = login(client, oid)
    assert client.post("/admin/proofs", data={**GOOD, field: value, "csrf_token": tok}).status_code == 400
    assert proofs(oid) == []


def test_csrf_is_required(client):
    from app.main import validate_csrf
    oid = make_org("a@example.org", "alpha")
    tok = login(client, oid)
    app.dependency_overrides.pop(validate_csrf, None)  # the fixture disables CSRF; turn it back on here
    try:
        assert client.post("/admin/proofs", data=GOOD).status_code in (403, 422)
        assert client.post("/admin/proofs", data={**GOOD, "csrf_token": "wrong"}).status_code == 403
        assert proofs(oid) == []
    finally:
        app.dependency_overrides[validate_csrf] = lambda: None


def test_an_entity_cannot_touch_another_entitys_proofs(client):
    a = make_org("a@example.org", "alpha")
    b = make_org("b@example.org", "bravo")
    tok = login(client, a)
    client.post("/admin/proofs", data={**GOOD, "csrf_token": tok})
    [p] = proofs(a)
    client.cookies.clear()
    tok = login(client, b)
    assert client.post(f"/admin/proofs/{p.id}", data={**GOOD, "label": "Hacked", "csrf_token": tok}).status_code == 404
    assert client.post(f"/admin/proofs/{p.id}/delete", data={"csrf_token": tok}).status_code == 404
    assert proofs(a)[0].label == "Local news"


def test_html_is_escaped_and_shown_with_notice_and_no_seal(client):
    oid = make_org("a@example.org", "alpha")
    tok = login(client, oid)
    client.post("/admin/proofs", data={**GOOD, "label": "<b>bold</b><script>x()</script>", "note": "<i>n</i>", "kind": "other", "csrf_token": tok})
    page = client.get("/stories/alpha-story", cookies={"lang": "en"}).text
    assert "<script>x()" not in page and "&lt;b&gt;bold&lt;/b&gt;" in page and "&lt;i&gt;n&lt;/i&gt;" in page
    assert TRANSLATIONS["en"]["proof.informed"] in page
    assert 'href="https://news.example.org/rescue" target="_blank" rel="noopener noreferrer nofollow"' in page
    assert TRANSLATIONS["en"]["proof.kind.other"] in page
    dash = client.get("/admin").text
    assert "<script>x()" not in dash


def test_section_disappears_without_proofs(client):
    make_org("a@example.org", "alpha")
    page = client.get("/stories/alpha-story", cookies={"lang": "en"}).text
    assert TRANSLATIONS["en"]["proof.informed"] not in page and 'class="public-contact proofs"' not in page


def test_site_history_only_facts_without_zero_values(client):
    oid = make_org("a@example.org", "alpha")
    page = client.get("/stories/alpha-story", cookies={"lang": "en"}).text
    assert "site-history" not in page  # brand-new, no updates, no confirmed help: nothing to show
    s = db()
    story = s.exec(select(Story)).first()
    s.add(StoryUpdate(story_id=story.id, organization_id=oid, body="Update"))
    s.commit(); s.close()
    page = client.get("/stories/alpha-story", cookies={"lang": "en"}).text
    assert "site-history" in page and "1 update published" in page
    assert " 0 " not in re.search(r'class="public-contact site-history".*?</div>', page, re.S).group(0)
    assert "Average rating" not in page  # rule of at least 3 ratings over 14 days is untouched


def test_map_links_only_with_public_address_and_are_encoded(client):
    make_org("a@example.org", "alpha", contact_address="Rua São João, 10 & Cia", contact_address_public=True)
    make_org("b@example.org", "bravo", contact_address="Rua Oculta 5", contact_address_public=False)
    shown = client.get("/stories/alpha-story", cookies={"lang": "pt"}).text
    q = quote("Rua São João, 10 & Cia, City, Country", safe="")
    assert f"https://www.google.com/maps/search/?api=1&amp;query={q}" in shown
    assert f"https://www.openstreetmap.org/search?query={q}" in shown
    assert "Ver no mapa (Google Maps)" in shown and "Ver no mapa (OpenStreetMap)" in shown
    assert 'rel="noopener noreferrer"' in shown and "<iframe" not in shown
    hidden = client.get("/stories/bravo-story", cookies={"lang": "pt"}).text
    assert "openstreetmap" not in hidden and "Rua Oculta" not in hidden and "Rua+Oculta" not in hidden and "Rua%20Oculta" not in hidden
    assert "Ver no mapa" not in hidden


def test_csp_is_not_loosened_for_maps(client):
    csp = client.get("/").headers["content-security-policy"]
    assert "google" not in csp and "openstreetmap" not in csp and "frame-src" not in csp.replace("frame-src 'none'", "")


def test_country_data_comes_only_from_the_rules_file():
    rules = {r["code"]: r for r in json.loads((ROOT / "app/data/country_rules.json").read_text(encoding="utf-8"))}
    assert ordered_proof_kinds(rules["BR"])[:2] == ["registry_entry", "tax_status"]
    assert ordered_proof_kinds(rules["XX"]) == list(PROOF_KINDS)
    assert set(ordered_proof_kinds(rules["BR"])) == set(PROOF_KINDS)
    main_src = (ROOT / "app/main.py").read_text(encoding="utf-8")
    block = main_src[main_src.index("PROOF_KINDS = ("):main_src.index("HELP_TYPES =")]
    assert "BR" not in block and "Brasil" not in block


def test_new_keys_in_all_languages_and_no_forbidden_words():
    en = json.loads((ROOT / "app/locales/en.json").read_text(encoding="utf-8"))
    keys = {k for k in en if k.startswith(("proof.", "history.", "map."))} | {"err.proof_url_invalid", "err.proof_kind_invalid", "err.proof_limit", "contact.address_warning"}
    assert len(keys) > 30
    for code in LANGUAGES:
        data = json.loads((ROOT / "app/locales" / f"{code}.json").read_text(encoding="utf-8"))
        assert keys <= set(data), code
        assert not [k for k in keys if FORBIDDEN.search(data[k])], code
        assert not [k for k in keys if "(s)" in data[k] or "(es)" in data[k]], code
    assert "O mapa mostra a rua e a fachada do lugar." in json.loads((ROOT / "app/locales/pt.json").read_text(encoding="utf-8"))["contact.address_warning"]
    assert "The map shows the street and the front of the place." in en["contact.address_warning"]


@pytest.mark.parametrize("code", sorted(LANGUAGES))
def test_dashboard_and_story_render_without_raw_keys(client, code):
    oid = make_org("a@example.org", "alpha", contact_address="Rua 1", contact_address_public=True)
    tok = login(client, oid)
    client.post("/admin/proofs", data={**GOOD, "csrf_token": tok})
    for path in ("/admin", "/stories/alpha-story"):
        text = re.sub(r"<[^>]+>", " ", client.get(path, cookies={"lang": code}).text)
        assert not re.search(r"\b(proof|history|map|err)\.[a-z_.]+\b", text), (code, path)


def test_hyphens_are_off_for_titles():
    css = (ROOT / "app/static/css/style.css").read_text(encoding="utf-8")
    assert re.search(r"h1,h2\{hyphens:none", css)


def test_migration_up_and_down():
    import sqlite3, tempfile
    from alembic import command
    from alembic.config import Config
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "m.db"
        url = f"sqlite:///{path.as_posix()}"
        cfg = Config(str(ROOT / "alembic.ini"))
        cfg.set_main_option("script_location", str(ROOT / "migrations"))
        cfg.set_main_option("sqlalchemy.url", url)
        old = settings.database_url
        settings.database_url = url
        try:
            command.upgrade(cfg, "head")
            tables = {r[0] for r in sqlite3.connect(path).execute("select name from sqlite_master where type='table'")}
            assert "organization_proof" in tables
            command.downgrade(cfg, "0010_registration_kind")
            tables = {r[0] for r in sqlite3.connect(path).execute("select name from sqlite_master where type='table'")}
            assert "organization_proof" not in tables
            command.upgrade(cfg, "head")
        finally:
            settings.database_url = old
