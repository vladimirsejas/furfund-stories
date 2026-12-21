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


def test_empty_contact_fields_do_not_appear(client):
    make_public_story(client)
    page = client.get("/stories/safe-story", cookies={"lang": "en"}).text
    assert "public-contact" not in page and "Provided by the organization" not in page


@pytest.mark.parametrize("code", sorted(LANGUAGES))
def test_filled_fields_show_label_and_disclaimer_in_every_language(client, code):
    make_public_story(client)
    _set(contact_website="https://shelter.example.org", contact_phone="+00 11 2222-3333", contact_address="Example Street 1, Example City")
    page = client.get("/stories/safe-story", cookies={"lang": code}).text
    block = re.search(r'<div class="public-contact">.*?</div>', page, re.S).group(0)
    assert TRANSLATIONS[code]["contact.informed_label"] in block and TRANSLATIONS[code]["contact.disclaimer"] in block
    assert "https://shelter.example.org" in block and "+00 11 2222-3333" in block and "Example Street 1" in block
    assert not FORBIDDEN.search(re.sub(r"<[^>]+>", " ", block))
    assert "contact." not in re.sub(r"<[^>]+>", " ", block)


def test_only_filled_fields_are_listed(client):
    make_public_story(client)
    _set(contact_phone="+00 11 2222-3333")
    block = re.search(r'<div class="public-contact">.*?</div>', client.get("/stories/safe-story", cookies={"lang": "en"}).text, re.S).group(0)
    assert "Phone:" in block and "Website:" not in block and "Address:" not in block


def test_registration_accepts_blank_contact_and_stores_filled_values(client):
    base = {"name": "Abrigo", "city": "Rio Claro", "country": "Brasil", "country_code": "BR", "registration_number": "11222333000181", "password": "senha-segura-123"}
    assert client.post("/admin/organizations", data={**base, "email": "a@example.org"}).status_code == 303
    client.cookies.clear()
    ok = client.post("/admin/organizations", data={**base, "email": "b@example.org", "contact_website": "https://b.example.org", "contact_phone": "(11) 2222-3333", "contact_address": "Rua Exemplo, 1"})
    assert ok.status_code == 303
    session = next(app.dependency_overrides[get_session]())
    try:
        rows = {o.email: o for o in session.exec(select(Organization)).all()}
    finally:
        session.close()
    assert rows["a@example.org"].contact_website == "" and rows["b@example.org"].contact_phone == "(11) 2222-3333"


@pytest.mark.parametrize("field,value", [("contact_website", "javascript:alert(1)"), ("contact_website", "ftp://x.example.org"), ("contact_website", "https://a b.example"), ("contact_phone", "call me maybe")])
def test_invalid_contact_values_are_refused(client, field, value):
    base = {"name": "Abrigo", "city": "Rio Claro", "country": "Brasil", "country_code": "BR", "registration_number": "11222333000181", "password": "senha-segura-123", "email": "c@example.org"}
    assert client.post("/admin/organizations", data={**base, field: value}).status_code == 400


def test_dashboard_can_update_and_clear_contact(client):
    make_public_story(client)
    org_id = _set()
    client.cookies.set("furfund_session", make_session_token(org_id))
    assert "/admin/contact" in client.get("/admin").text
    assert client.post("/admin/contact", data={"contact_website": "https://x.example.org", "contact_phone": "", "contact_address": ""}).status_code == 303
    assert "https://x.example.org" in client.get("/stories/safe-story").text
    assert client.post("/admin/contact", data={"contact_website": "", "contact_phone": "", "contact_address": ""}).status_code == 303
    assert "public-contact" not in client.get("/stories/safe-story").text


def test_contact_keys_exist_in_all_languages_without_forbidden_words():
    keys = {k for k in json.loads((ROOT / "app/locales/en.json").read_text(encoding="utf-8")) if k.startswith("contact.")}
    assert len(keys) >= 12
    for code in LANGUAGES:
        data = json.loads((ROOT / "app" / "locales" / f"{code}.json").read_text(encoding="utf-8"))
        assert {k for k in data if k.startswith("contact.")} == keys
        assert not [k for k in keys if FORBIDDEN.search(data[k])]
