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


# --- B1 -------------------------------------------------------------------------------------------
def test_logging_into_your_own_account_does_not_reset_the_address_limit(client):
    signup(client)
    client.cookies.clear()

    def login(email, password):
        client.cookies.clear()
        return client.post("/login", data={"email": email, "password": password}).headers["location"]

    for index in range(4):
        assert login(f"target{index}@example.org", "wrong-password-123") == "/login?error=1"
    assert login("paws@example.org", PASSWORD) == "/admin"
    assert login("target4@example.org", "wrong-password-123") == "/login?error=1"
    assert login("target5@example.org", "wrong-password-123") == "/login?error=blocked"


# --- B2 -------------------------------------------------------------------------------------------
def test_a_copied_cookie_stops_working_after_logout(client):
    signup(client)
    stolen = client.cookies.get("furfund_session")
    assert client.post("/logout").status_code == 303
    client.cookies.set("furfund_session", stolen)
    refused = client.get("/admin", headers=HTML)
    assert refused.status_code == 401 and 'href="/login"' in refused.text
    client.cookies.clear()
    assert client.post("/login", data={"email": "paws@example.org", "password": PASSWORD}).status_code == 303
    assert client.get("/admin").status_code == 200


def test_cookies_issued_before_session_versions_still_work(client):
    from app.security import serializer

    signup(client)
    client.cookies.clear()
    with db() as session:
        organization_id = session.exec(select(Organization.id)).one()
    client.cookies.set("furfund_session", serializer.dumps({"organization_id": organization_id}))
    assert client.get("/admin").status_code == 200


def test_session_version_migration_keeps_existing_accounts(tmp_path, monkeypatch):
    from alembic import command
    from sqlalchemy import create_engine, text

    from tests.test_migrations import migration_config

    monkeypatch.delenv("DATABASE_URL", raising=False)
    url = f"sqlite:///{tmp_path / 'old.db'}"
    config = migration_config(url)
    command.upgrade(config, "0013_stored_files")
    engine = create_engine(url)
    with engine.begin() as connection:
        connection.execute(text(
            "INSERT INTO organization (slug, name, description, city, country, email, password_hash, created_at) "
            "VALUES ('old', 'Old', '', 'c', 'c', 'old@example.org', 'h', '2026-01-01 00:00:00')"))
    command.upgrade(config, "head")
    with engine.connect() as connection:
        assert connection.execute(text("SELECT session_version FROM organization")).scalar_one() == 0
    command.downgrade(config, "0013_stored_files")
    command.upgrade(config, "head")
    engine.dispose()


def test_session_version_migration_is_one_additive_column_on_postgres(monkeypatch, capsys):
    from alembic import command

    from tests.test_migrations import migration_config

    monkeypatch.delenv("DATABASE_URL", raising=False)
    config = migration_config("postgresql://user:x@localhost/db")
    command.upgrade(config, "0013_stored_files:0014_session_version", sql=True)
    sql = capsys.readouterr().out
    assert "ALTER TABLE organization ADD COLUMN session_version INTEGER DEFAULT '0' NOT NULL;" in sql
    assert "DROP" not in sql


# --- B3 -------------------------------------------------------------------------------------------
@pytest.mark.parametrize("length", [100, 154, 160])
def test_long_names_produce_slugs_that_fit_the_columns(client, length):
    name = ("Refuge " * 30)[:length - 1] + "x"
    for email in ("a@example.org", "b@example.org"):
        assert signup(client, name=name, email=email).status_code == 303
    animal_name = ("Bartholomew " * 10)[:99] + "x"
    publish(client, name=animal_name, title="one")
    publish(client, name=animal_name, title="two")
    with db() as session:
        assert all(len(slug) <= 80 for slug in session.exec(select(Organization.slug)).all())
        assert all(len(slug) <= 100 for slug in session.exec(select(Animal.slug)).all())
        assert all(len(slug) <= 120 for slug in session.exec(select(Story.slug)).all())


def test_nul_characters_are_refused_with_a_clear_400(client):
    response = signup(client, name="Bad\x00name")
    assert response.status_code == 400 and "not allowed" in response.text
    signup(client)
    assert publish(client, name="N\x00").status_code == 400
    assert client.post("/admin/contact", data={"contact_address": "a\x00"}).status_code == 400
    assert client.post("/login", data={"email": "a\x00@example.org", "password": "x"}).status_code == 400
    assert client.get("/", params={"q": "a\x00"}).status_code == 400
    assert client.get("/stories/a%00").status_code == 400


# --- B4 -------------------------------------------------------------------------------------------
@pytest.mark.parametrize("url", ["https://bit.ly/x", "https://tinyurl.com/x"])
def test_reference_link_refuses_shorteners(client, url):
    response = signup(client, reference_url=url)
    assert response.status_code == 400 and "err-reference_url" in response.text


# --- B5 -------------------------------------------------------------------------------------------
@pytest.mark.parametrize("folder", ["static", "uploads"])
def test_absurdly_long_file_names_are_404(client, folder):
    assert client.get(f"/{folder}/{'a' * 300}").status_code == 404


# --- B6 -------------------------------------------------------------------------------------------
def test_percent_and_underscore_are_searched_as_text(client):
    signup(client)
    with db() as session:
        organization = session.exec(select(Organization)).one()
        organization.status = "approved"
        session.add(organization)
        session.commit()
    for index, name in enumerate(["Bob_1", "Bob21", "100% Rex", "Wow!"]):
        publish(client, name=name, title=str(index))

    def found(q):
        return sorted(html.unescape(n) for n in re.findall(r"<h3>(.*?)</h3>", client.get("/", params={"q": q}).text))

    assert found("Bob_") == ["Bob_1"] and found("%") == ["100% Rex"] and found("!") == ["Wow!"]
    assert found("bob") == ["Bob21", "Bob_1"]
