"""One test per fix of the final round (groups A to D)."""
import html
import re

import pytest
from sqlmodel import Session, select

import app.main as main
from app.database import get_session
from app.main import app
from app.models import Animal, Organization, Sponsorship, Story
from app.security import _login_failures, hash_password

PASSWORD = "senha-bem-longa-123"
HTML = {"accept": "text/html"}


@pytest.fixture(autouse=True)
def clean_throttle():
    _login_failures.clear()
    yield
    _login_failures.clear()


def db() -> Session:
    return next(app.dependency_overrides[get_session]())


def signup_data(**changes) -> dict:
    data = {"name": "Happy Paws", "city": "Nairobi", "country_code": "KE", "registration_kind": "independent",
            "reference_url": "https://example.org/paws",
            "reference_note": "I foster street cats and publish every rescue on a public page.",
            "email": "paws@example.org", "password": PASSWORD}
    data.update(changes)
    data.setdefault("email_confirm", data["email"])
    return data


def signup(client, **changes):
    return client.post("/admin/organizations", data=signup_data(**changes), headers=HTML)


def publish(client, name="Bila", title="Bila waits", **more):
    return client.post("/admin/animals", data={"name": name, "species": "dog", "story_title": title,
                                               "story_body": "A calm dog.", **more}, headers=HTML)


def alerts(response) -> str:
    return html.unescape(" | ".join(re.findall(r'role="alert"[^>]*>(.*?)<', response.text)))


# --- A1 -------------------------------------------------------------------------------------------
@pytest.mark.parametrize("field,changes", [
    ("contact_website", {"contact_website": "http://example.org"}),
    ("contact_address", {"contact_address": "a" * 301}),
    ("description", {"description": "d" * 2001}),
    ("legal_name", {"legal_name": "l" * 161}),
    ("bank_display_name", {"bank_display_name": "b" * 161}),
    ("payment_info", {"payment_info": "p" * 1001}),
    ("registry_url", {"registration_kind": "registered", "registration_number": "VR 1", "registry_name": "Register"}),
    ("registry_name", {"registration_kind": "registered", "registration_number": "VR 1",
                       "registry_name": "r" * 161, "registry_url": "https://example.org"}),
    ("country_code", {"country_code": "??"}),
])
def test_every_signup_error_is_shown_beside_its_field(client, field, changes):
    response = signup(client, **changes)
    assert response.status_code == 400
    message = re.search(rf'id="err-{field}">(.*?)<', response.text)
    assert message and message[1].strip(), alerts(response)


def test_signup_error_without_a_field_is_spelled_out(client):
    response = client.post("/admin/organizations", headers=HTML,
                           data=signup_data(registration_kind="registered", registration_number="1",
                                            registry_name="x" * 5, registry_url="ftp://example.org"))
    assert response.status_code == 400 and "err-registry_url" in response.text


def test_signup_still_works_as_a_browser_without_javascript_sends_it(client):
    # every field of the form is submitted, the ones of the other kind empty
    response = signup(client, legal_name="", description="", registry_name="", registration_number="",
                      registry_url="", bank_display_name="", payment_info="", contact_website="",
                      contact_address="")
    assert response.status_code == 303 and response.headers["location"] == "/admin"


# --- A2 -------------------------------------------------------------------------------------------
def _competitor(monkeypatch, **fields):
    """Another sign-up lands between the checks and the write, exactly as two simultaneous requests would."""
    real = main.hash_password
    done = []

    def racing(password):
        if not done:
            done.append(True)
            with db() as session:
                session.add(Organization(city="x", country="x", password_hash=hash_password(PASSWORD), **fields))
                session.commit()
        return real(password)

    monkeypatch.setattr(main, "hash_password", racing)


def test_same_email_at_the_same_instant_is_a_normal_409(client, monkeypatch):
    _competitor(monkeypatch, slug="someone", name="Someone", email="paws@example.org")
    response = signup(client, password="another-long-password")
    assert response.status_code == 409 and "err-email" in response.text


def test_same_name_at_the_same_instant_gets_another_address(client, monkeypatch):
    _competitor(monkeypatch, slug="happy-paws", name="Happy Paws", email="other@example.org")
    assert signup(client).status_code == 303
    with db() as session:
        assert session.exec(select(Organization.slug).where(Organization.email == "paws@example.org")).one() == "happy-paws-2"


# --- A3 -------------------------------------------------------------------------------------------
def test_sending_the_signup_again_with_the_same_password_opens_the_panel(client):
    assert signup(client).status_code == 303
    client.cookies.clear()
    again = signup(client)
    assert again.status_code == 303 and again.headers["location"] == "/admin"
    assert client.get("/admin").status_code == 200
    with db() as session:
        assert len(session.exec(select(Organization)).all()) == 1


def test_signup_with_another_password_keeps_the_409_and_counts_as_a_login_try(client):
    signup(client)
    client.cookies.clear()
    for _ in range(5):
        assert signup(client, password="not-the-right-password").status_code == 409
    # locked like /login: now even the right password is not tried
    assert signup(client).status_code == 409


# --- A4 -------------------------------------------------------------------------------------------
def test_pending_organization_returns_to_the_panel_after_publishing(client):
    main.settings.auto_approve = False
    signup(client)
    response = publish(client)
    assert response.headers["location"] == "/admin?published=pending"
    assert "as soon as your organization is approved" in client.get(response.headers["location"]).text


def test_approved_organization_still_goes_to_the_public_page(client):
    signup(client)
    main.settings.auto_approve = True
    with db() as session:
        organization = session.exec(select(Organization)).one()
        organization.status = "approved"
        session.add(organization)
        session.commit()
    assert publish(client).headers["location"] == "/stories/bila"


# --- A5 -------------------------------------------------------------------------------------------
def test_publishing_twice_in_a_row_creates_one_animal(client):
    signup(client)
    first, second = publish(client), publish(client)
    assert first.headers["location"] == second.headers["location"]
    publish(client, title="A different story")
    with db() as session:
        assert len(session.exec(select(Animal)).all()) == 2 and len(session.exec(select(Story)).all()) == 2


def test_publish_form_disables_its_button(client):
    signup(client)
    page = client.get("/admin").text
    assert "data-submit-once" in page and "/static/js/submit-once.js" in page
    assert client.get("/static/js/submit-once.js").status_code == 200


# --- A6 -------------------------------------------------------------------------------------------
def test_refreshing_after_offering_help_does_not_record_it_twice(client):
    signup(client)
    with db() as session:
        organization = session.exec(select(Organization)).one()
        organization.status = "approved"
        session.add(organization)
        session.commit()
    slug = publish(client).headers["location"].rsplit("/", 1)[1]
    response = client.post(f"/stories/{slug}/sponsorships", data={"public_name": "Sam", "help_type": "food"})
    assert response.status_code == 303 and response.headers["location"] == "/sponsorships/created"
    first = client.get("/sponsorships/created")
    link = re.search(r'href="([^"]+/sponsorships/manage/[^"]+)"', first.text)[1]
    refreshed = client.get("/sponsorships/created")
    assert "/sponsorships/manage/" not in refreshed.text and "shown only once" in refreshed.text
    assert client.get(link).status_code == 200
    with db() as session:
        assert len(session.exec(select(Sponsorship)).all()) == 1
