import json
import re
from pathlib import Path

import pytest
from sqlmodel import select

from app.database import get_session
from app.i18n import LANGUAGES, TRANSLATIONS
from app.main import app
from app.models import Organization
from app.security import make_session_token
from tests.test_donor_protection import make_public_story

ROOT = Path(__file__).resolve().parents[1]
FORBIDDEN = re.compile(r"verificad|garantid|\boficial|\bverified|\bofficial|vérifié|officiel|verifiziert|offiziell", re.I)
ADDRESS = "Example Street 1, Example City"


def _set(**fields):
    session = next(app.dependency_overrides[get_session]())
    try:
        org = session.exec(select(Organization)).first()
        for key, value in fields.items():
            setattr(org, key, value)
        session.add(org)
        session.commit()
        return org.id
    finally:
        session.close()


def _all_public_pages(client):
    pages = []
    for lang in LANGUAGES:
        for path in ("/", "/stories/safe-story", "/about", "/?q=Milo", "/?country=Example+Country"):
            pages.append(client.get(path, cookies={"lang": lang}).text)
    return pages


def test_empty_fields_do_not_appear(client):
    make_public_story(client)
    page = client.get("/stories/safe-story", cookies={"lang": "en"}).text
    assert "public-contact" not in page and "Provided by the organization" not in page


def test_address_filled_but_box_unticked_is_in_no_public_page_nor_html(client):
    make_public_story(client)
    _set(contact_address=ADDRESS, contact_address_public=False)
    for page in _all_public_pages(client):
        assert ADDRESS not in page and "Example Street" not in page
    # With a link only, visits are arranged with the organization.
    _set(contact_website="https://shelter.example.org")
    page = client.get("/stories/safe-story", cookies={"lang": "en"}).text
    assert "Visits are arranged with the organization" in page and "Example Street" not in page


@pytest.mark.parametrize("code", sorted(LANGUAGES))
def test_ticked_box_shows_address_and_link_with_label_in_every_language(client, code):
    make_public_story(client)
    _set(contact_website="https://wa.me/00000000000", contact_address=ADDRESS, contact_address_public=True)
    page = client.get("/stories/safe-story", cookies={"lang": code}).text
    block = re.search(r'<div class="public-contact">.*?</div>', page, re.S).group(0)
    assert TRANSLATIONS[code]["contact.informed_label"] in block and TRANSLATIONS[code]["contact.disclaimer"] in block
    assert "https://wa.me/00000000000" in block and ADDRESS in block
    assert TRANSLATIONS[code]["contact.visits_arranged"] not in block
    text = re.sub(r"<[^>]+>", " ", block)
    assert not FORBIDDEN.search(text) and "contact." not in text


def test_ticked_box_with_empty_address_shows_nothing_and_no_phone_anywhere(client):
    make_public_story(client)
    _set(contact_address="", contact_address_public=True)
    assert "public-contact" not in client.get("/stories/safe-story").text
    assert not hasattr(Organization, "contact_phone")
    for lang in LANGUAGES:
        assert 'type="tel"' not in client.get("/register", cookies={"lang": lang}).text


def test_registration_and_dashboard_forms_have_checkbox_and_warning_in_every_language(client):
    for lang in LANGUAGES:
        page = client.get("/register", cookies={"lang": lang}).text
        assert 'name="contact_address_public"' in page and "checked" not in page.split('name="contact_address_public"')[1][:60]
        assert TRANSLATIONS[lang]["contact.address_warning"] in page


def test_registration_blank_ok_and_box_ignored_without_address(client):
    base = {"name": "Abrigo", "city": "Rio Claro", "country": "Brasil", "country_code": "BR", "registration_number": "11222333000181", "password": "senha-segura-123"}
    assert client.post("/admin/organizations", data={**base, "email": "a@example.org"}).status_code == 303
    client.cookies.clear()
    assert client.post("/admin/organizations", data={**base, "email": "b@example.org", "contact_address_public": "true"}).status_code == 303
    client.cookies.clear()
    ok = client.post("/admin/organizations", data={**base, "email": "c@example.org", "contact_website": "https://c.example.org", "contact_address": "Rua Exemplo, 1", "contact_address_public": "true"})
    assert ok.status_code == 303
    session = next(app.dependency_overrides[get_session]())
    try:
        rows = {o.email: o for o in session.exec(select(Organization)).all()}
    finally:
        session.close()
    assert rows["a@example.org"].contact_address_public is False
    assert rows["b@example.org"].contact_address_public is False
    assert rows["c@example.org"].contact_address_public is True and rows["c@example.org"].contact_address == "Rua Exemplo, 1"


@pytest.mark.parametrize("value", ["http://insecure.example.org", "javascript:alert(1)", "ftp://x.example.org", "https://a b.example", "wa.me/123"])
def test_only_https_links_are_accepted(client, value):
    base = {"name": "Abrigo", "city": "Rio Claro", "country": "Brasil", "country_code": "BR", "registration_number": "11222333000181", "password": "senha-segura-123", "email": "d@example.org"}
    assert client.post("/admin/organizations", data={**base, "contact_website": value}).status_code == 400


def test_dashboard_can_show_hide_and_clear(client):
    make_public_story(client)
    org_id = _set()
    client.cookies.set("furfund_session", make_session_token(org_id))
    assert "/admin/contact" in client.get("/admin").text
    data = {"contact_website": "https://x.example.org", "contact_address": ADDRESS}
    assert client.post("/admin/contact", data=data).status_code == 303
    assert ADDRESS not in client.get("/stories/safe-story").text  # hidden by default
    assert client.post("/admin/contact", data={**data, "contact_address_public": "true"}).status_code == 303
    assert ADDRESS in client.get("/stories/safe-story").text
    assert client.post("/admin/contact", data={**data}).status_code == 303  # box unticked again
    assert ADDRESS not in client.get("/stories/safe-story").text
    assert client.post("/admin/contact", data={}).status_code == 303
    assert "public-contact" not in client.get("/stories/safe-story").text


def test_individual_animals_have_no_address_field():
    from app.models import Animal
    assert not [c for c in Animal.__table__.columns.keys() if "address" in c or "contact" in c]


def test_supporters_give_only_a_nickname():
    from app.models import Sponsorship
    names = set(Sponsorship.__table__.columns.keys())
    assert not [n for n in names if re.search(r"mail|phone|address|contact", n)]


def test_contact_keys_exist_in_all_languages_without_forbidden_words():
    keys = {k for k in json.loads((ROOT / "app/locales/en.json").read_text(encoding="utf-8")) if k.startswith("contact.")}
    assert {"contact.show_address", "contact.address_warning", "contact.visits_arranged"} <= keys
    assert not {k for k in keys if "phone" in k}
    for code in LANGUAGES:
        data = json.loads((ROOT / "app" / "locales" / f"{code}.json").read_text(encoding="utf-8"))
        assert {k for k in data if k.startswith("contact.")} == keys
        assert not [k for k in keys if FORBIDDEN.search(data[k])]
