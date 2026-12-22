import json
import re
from pathlib import Path

import pytest
from sqlmodel import select

from app.config import settings
from app.database import get_session
from app.i18n import LANGUAGES, TRANSLATIONS
from app.main import app
from app.models import Animal, Organization, Story

ROOT = Path(__file__).resolve().parents[1]
FORBIDDEN = re.compile(r"verificad|garantid|\boficial|\bverified|\bofficial|vérifié|officiel|verifiziert|offiziell", re.I)
NOTE = "I take in stray dogs at my home, vaccinate them with a local clinic and post updates every week."
BASE = {"name": "Maria Rescues", "city": "Sample City", "country": "Sample Country", "country_code": "XX", "password": "senha-segura-123"}
INDEP = {**BASE, "registration_kind": "independent", "reference_url": "https://clinic.example.org/about-maria", "reference_note": NOTE}


def _orgs():
    session = next(app.dependency_overrides[get_session]())
    try:
        return {o.email: o for o in session.exec(select(Organization)).all()}
    finally:
        session.close()


def test_independent_registers_without_registration_number_and_stays_pending(client):
    assert client.post("/admin/organizations", data={**INDEP, "email": "i@example.org"}).status_code == 303
    org = _orgs()["i@example.org"]
    assert org.registration_kind == "independent" and org.status == "pending"
    assert org.registration_number == "" and org.registry_url == "" and org.reference_url.startswith("https://")


def test_auto_approve_never_applies_to_independent_but_still_to_registered(client, monkeypatch):
    monkeypatch.setattr(settings, "auto_approve", True)
    assert client.post("/admin/organizations", data={**INDEP, "email": "i@example.org"}).status_code == 303
    client.cookies.clear()
    reg = {**BASE, "country_code": "BR", "country": "Brasil", "registration_number": "11222333000181", "email": "r@example.org"}
    assert client.post("/admin/organizations", data=reg).status_code == 303
    orgs = _orgs()
    assert orgs["i@example.org"].status == "pending" and orgs["r@example.org"].status == "approved"


@pytest.mark.parametrize("field,value", [
    ("reference_url", ""), ("reference_url", "http://clinic.example.org"), ("reference_url", "javascript:alert(1)"),
    ("reference_url", "https://a b.example"), ("reference_note", ""), ("reference_note", "too short"),
    ("reference_note", "x" * 501),
])
def test_independent_needs_https_reference_and_a_real_description(client, field, value):
    assert client.post("/admin/organizations", data={**INDEP, field: value, "email": "i@example.org"}).status_code == 400


def test_registered_organization_is_unchanged_including_document_check(client):
    reg = {**BASE, "country_code": "BR", "country": "Brasil", "email": "r@example.org"}
    assert client.post("/admin/organizations", data={**reg, "registration_number": "11222333000182"}).status_code == 400
    assert client.post("/admin/organizations", data={**reg, "registration_number": ""}).status_code == 400
    ok = client.post("/admin/organizations", data={**reg, "registration_number": "11222333000181"})
    assert ok.status_code == 303
    org = _orgs()["r@example.org"]
    assert org.registration_kind == "registered" and org.reference_url == "" and org.registration_number == "11222333000181"
    client.cookies.clear()
    # An unknown kind value is treated as the default, never as independent.
    assert client.post("/admin/organizations", data={**reg, "email": "x@example.org", "registration_kind": "whatever", "registration_number": "11222333000181"}).status_code == 303
    assert _orgs()["x@example.org"].registration_kind == "registered"


def _make_independent_story(client):
    session = next(app.dependency_overrides[get_session]())
    try:
        org = Organization(slug="maria", name="Maria Rescues", legal_name="Maria Rescues", city="Sample City", country="Sample Country",
                           email="maria@example.org", password_hash="x", status="approved", registration_kind="independent",
                           reference_url="https://clinic.example.org/about-maria", reference_note=NOTE)
        session.add(org)
        session.commit()
        session.refresh(org)
        animal = Animal(organization_id=org.id, slug="rex", name="Rex", species="Dog")
        session.add(animal)
        session.commit()
        session.refresh(animal)
        session.add(Story(organization_id=org.id, animal_id=animal.id, slug="rex-story", title="Rex", body="Fictional.", published=True))
        session.commit()
    finally:
        session.close()


@pytest.mark.parametrize("code", sorted(LANGUAGES))
def test_badge_reference_and_extra_notice_on_story_and_home_in_every_language(client, code):
    _make_independent_story(client)
    story = client.get("/stories/rex-story", cookies={"lang": code}).text
    home = client.get("/", cookies={"lang": code}).text
    t = TRANSLATIONS[code]
    assert t["kind.badge"] in story and t["kind.badge"] in home
    assert t["kind.reference_label"] in story and "https://clinic.example.org/about-maria" in story and NOTE in story
    assert t["notice.independent"] in story
    assert t["register.registration_number"] + ":" not in story  # no registration number line
    assert t["notice.irreversible"] in story and t["notice.open_source"].split("{")[0] in story  # base notice still there
    assert not FORBIDDEN.search(re.sub(r"<[^>]+>", " ", story))
    assert "kind." not in re.sub(r"<[^>]+>", " ", story) and "notice.independent" not in story


def test_registered_story_has_no_badge_and_no_extra_sentence(client):
    from tests.test_donor_protection import make_public_story
    make_public_story(client)
    page = client.get("/stories/safe-story", cookies={"lang": "en"}).text
    assert "No formal registration" not in page and TRANSLATIONS["en"]["notice.independent"] not in page
    assert "REG-123" in page


def test_operator_screen_shows_kind_reference_and_description_prominently(client):
    from app.security import make_session_token
    client.post("/admin/organizations", data={**INDEP, "email": "i@example.org"})
    client.cookies.clear()
    session = next(app.dependency_overrides[get_session]())
    op = Organization(slug="op", name="Op", city="c", country="c", email="op@example.org", password_hash="x", status="approved")
    session.add(op)
    session.commit()
    session.refresh(op)
    session.close()
    settings.operator_emails = {"op@example.org"}
    client.cookies.set("furfund_session", make_session_token(op.id))
    page = client.get("/operator", cookies={"lang": "en"}).text
    assert "operator-independent" in page and "https://clinic.example.org/about-maria" in page and NOTE in page
    assert TRANSLATIONS["en"]["kind.independent"] in page


def test_notice_keys_are_checked_at_startup():
    from app import i18n
    assert "notice.independent" in i18n.REQUIRED_NOTICE_KEYS


def test_new_keys_exist_in_all_languages_without_forbidden_words():
    en = json.loads((ROOT / "app/locales/en.json").read_text(encoding="utf-8"))
    keys = {k for k in en if k.startswith("kind.")} | {"notice.independent", "err.reference_url_invalid", "err.reference_note_invalid"}
    assert len(keys) >= 11
    for code in LANGUAGES:
        data = json.loads((ROOT / "app" / "locales" / f"{code}.json").read_text(encoding="utf-8"))
        assert keys <= set(data), code
        assert not [k for k in keys if FORBIDDEN.search(data[k])], code


def test_migration_upgrades_keeps_old_rows_registered_and_downgrades():
    import sqlite3
    import tempfile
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
            command.upgrade(cfg, "0009_contact_link")
            conn = sqlite3.connect(path)
            conn.execute("INSERT INTO organization (slug,name,description,city,country,email,password_hash,legal_name,country_code,registration_number,registry_name,registry_url,bank_display_name,payment_info,contact_website,contact_address,contact_address_public,status,verification_level,created_at) VALUES ('old','Old','','c','c','o@example.org','x','Old','XX','1','','','','','','',0,'approved','informed','2026-01-01 00:00:00')")
            conn.commit()
            conn.close()
            command.upgrade(cfg, "head")
            conn = sqlite3.connect(path)
            row = conn.execute("SELECT registration_kind, reference_url, reference_note FROM organization").fetchone()
            conn.close()
            assert row == ("registered", "", "")
            command.downgrade(cfg, "0009_contact_link")
            conn = sqlite3.connect(path)
            cols = {r[1] for r in conn.execute("PRAGMA table_info(organization)")}
            conn.close()
            assert "registration_kind" not in cols and "reference_url" not in cols
            command.upgrade(cfg, "head")
        finally:
            settings.database_url = old


def test_other_country_organization_needs_only_its_number_and_waits_for_review(client, monkeypatch):
    monkeypatch.setattr(settings, "auto_approve", True)
    data = {**BASE, "registration_number": "ABC-1", "email": "n@example.org"}
    assert client.post("/admin/organizations", data=data).status_code == 303
    org = _orgs()["n@example.org"]
    assert org.status == "pending" and org.registry_url == "" and org.registry_name == ""


def test_form_never_asks_for_registry_name_or_link(client):
    page = client.get("/register").text
    assert 'name="registry_name"' not in page and 'name="registry_url"' not in page
    assert 'id="registered-fields"' in page and 'id="independent-fields"' in page


def test_each_person_picks_any_country_once(client):
    page = client.get("/register", cookies={"lang": "pt"}).text
    assert page.count('name="country_code"') == 1 and 'name="country"' not in page
    for code in ("BR", "JP", "ZA", "CA", "KE"):
        assert f'<option value="{code}">' in page
    data = {k: v for k, v in INDEP.items() if k != "country"}
    assert client.post("/admin/organizations", data={**data, "country_code": "JP", "email": "jp@example.org"}).status_code == 303
    org = _orgs()["jp@example.org"]
    assert org.country_code == "JP" and org.country


def test_story_without_number_shows_no_empty_lines_and_translates_country_and_species(client):
    _make_independent_story(client)
    session = next(app.dependency_overrides[get_session]())
    org = session.exec(select(Organization)).one()
    org.registration_kind, org.country_code = "registered", "ZA"
    session.add(org)
    session.commit()
    session.close()
    page = client.get("/stories/rex-story", cookies={"lang": "pt"}).text
    assert TRANSLATIONS["pt"]["register.registration_number"] + ":" not in page
    assert TRANSLATIONS["pt"]["notice.step1_no_number"] in page
    assert "África do Sul" in page and "Cão" in page
