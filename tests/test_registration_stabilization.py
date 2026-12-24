"""Sign-up and session stabilization: explicit type, form kept on error, e-mail typed twice, cookies bound to the account."""
import re
import pytest
from sqlmodel import Session, select, SQLModel
from app.main import app, validate_csrf
from app.models import Organization
from app.security import make_session_token
from app.database import get_session

HTML = {"accept": "text/html"}
INDEP = {
    "name": "Patinhas", "city": "Rio Claro", "country_code": "BR", "registration_kind": "independent",
    "reference_url": "https://example.org/perfil", "email": "p@example.org", "email_confirm": "p@example.org",
    "reference_note": "Cuido de gatos de rua ha anos; o perfil publico mostra as fotos e o trabalho.",
    "password": "senha-bem-longa-123",
}


def test_registered_without_number_keeps_the_form_and_explains_at_the_field(client):
    data = {**INDEP, "registration_kind": "registered", "reference_url": "", "reference_note": "", "registration_number": "",
            "description": "Texto que o usuario digitou"}
    r = client.post("/admin/organizations", data=data, headers=HTML)
    assert r.status_code == 400
    assert 'id="err-registration_number"' in r.text and "ndependent protector" in r.text
    assert 'value="Patinhas"' in r.text and 'value="p@example.org"' in r.text and "Texto que o usuario digitou" in r.text
    assert "senha-bem-longa-123" not in r.text           # the password is never sent back
    assert 'name="registration_kind"' in r.text and '<option value="registered" selected>' in r.text
    assert client.get("/admin").status_code == 401        # nothing half-made: no session, no account


def test_json_clients_still_get_the_plain_error(client):
    r = client.post("/admin/organizations", data={**INDEP, "registration_kind": "registered", "registration_number": ""})
    assert r.status_code == 400 and "detail" in r.json()


@pytest.mark.parametrize("value", ["whatever", "REGISTERED", "independente"])
def test_unknown_type_is_refused_and_never_becomes_registered(client, value):
    assert client.post("/admin/organizations", data={**INDEP, "registration_kind": value}).status_code == 400


def test_register_page_has_no_preselected_type_and_marks_it_required(client):
    page = client.get("/register").text
    select = re.search(r'<select name="registration_kind".*?</select>', page, re.S).group(0)
    assert "required" in select and '<option value="" selected disabled>' in select
    assert '<option value="registered" selected>' not in select and '<option value="independent" selected>' not in select


def test_email_confirmation_is_required_by_the_server(client):
    missing = {k: v for k, v in INDEP.items() if k != "email_confirm"}
    assert client.post("/admin/organizations", data={**missing, "email_confirm": ""}).status_code == 400
    assert client.post("/admin/organizations", data={**INDEP, "email_confirm": "outro@example.org"}).status_code == 400
    assert client.post("/admin/organizations", data={**INDEP, "email_confirm": " P@Example.org "}).status_code == 303


def test_duplicate_email_is_a_409_shown_at_the_email_field(client):
    assert client.post("/admin/organizations", data=INDEP).status_code == 303
    client.cookies.clear()
    r = client.post("/admin/organizations", data={**INDEP, "password": "another-long-password"}, headers=HTML)
    assert r.status_code == 409 and 'id="err-email"' in r.text


def test_valid_independent_signup_then_logout_then_login(client):
    assert client.post("/admin/organizations", data=INDEP).status_code == 303
    assert client.get("/admin").status_code == 200
    client.post("/logout"); client.cookies.clear()
    assert client.get("/admin").status_code == 401
    r = client.post("/login", data={"email": "P@example.org ", "password": "senha-bem-longa-123"})
    assert r.status_code == 303 and r.headers["location"] == "/admin"
    assert client.get("/admin").status_code == 200


def test_old_cookie_does_not_open_a_new_account_that_reuses_the_number(client, monkeypatch):
    import app.main as main
    from datetime import datetime, timedelta, timezone
    assert client.post("/admin/organizations", data=INDEP).status_code == 303
    old_cookie = make_session_token(1)
    # the database is recreated: a different person gets number 1 later
    with next(app.dependency_overrides[get_session]()) as s:
        org = s.exec(select(Organization)).first()
        org.created_at = datetime.now(timezone.utc) + timedelta(hours=1)   # created after the cookie was issued
        s.add(org); s.commit()
    client.cookies.clear(); client.cookies.set("furfund_session", old_cookie)
    assert client.get("/admin").status_code == 401


def test_cookie_of_the_same_account_keeps_working(client):
    assert client.post("/admin/organizations", data=INDEP).status_code == 303
    assert client.get("/admin").status_code == 200
