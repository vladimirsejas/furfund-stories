"""Release-readiness checks: security headers, authorization states, injection, accessibility."""
from html.parser import HTMLParser
from io import BytesIO

import pytest
from PIL import Image
from sqlmodel import select

from app.config import settings
from app.database import get_session
from app.i18n import LANGUAGES
from app.main import app
from app.models import Animal, Organization, Story
from tests.test_organization_approval import register, session_for


def db_session():
    return next(app.dependency_overrides[get_session]())


@pytest.fixture(autouse=True)
def _restore_settings():
    saved = (settings.auto_approve, set(settings.operator_emails))
    yield
    settings.auto_approve, settings.operator_emails = saved[0], saved[1]


def set_status(email, status):
    db = db_session()
    try:
        org = db.exec(select(Organization).where(Organization.email == email)).first()
        org.status = status
        db.add(org)
        db.commit()
        return org.id
    finally:
        db.close()


def png_bytes(size=(4, 4)):
    buffer = BytesIO()
    Image.new("RGB", size, "white").save(buffer, "PNG")
    return buffer.getvalue()


def make_story(email, slug):
    db = db_session()
    try:
        org = db.exec(select(Organization).where(Organization.email == email)).first()
        animal = Animal(organization_id=org.id, slug=slug, name="<b>Rex</b>", species="Dog")
        db.add(animal)
        db.commit()
        db.refresh(animal)
        story = Story(organization_id=org.id, animal_id=animal.id, slug=slug, title="T<script>alert(1)</script>",
                      body="<script>alert('x')</script> original text", published=True)
        db.add(story)
        db.commit()
        return org.id, story.id, animal.id
    finally:
        db.close()


# ---------- headers ----------
@pytest.mark.parametrize("path", ["/", "/login", "/health", "/static/css/style.css", "/does-not-exist"])
def test_security_headers_on_every_response(client, path):
    response = client.get(path)
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "DENY"
    assert "referrer-policy" in response.headers


# ---------- authorization states ----------
def test_operator_email_cannot_be_claimed_by_public_registration(client):
    settings.operator_emails = {"boss@example.org"}
    response = register(client, "boss@example.org")
    assert response.status_code == 409
    db = db_session()
    try:
        assert db.exec(select(Organization)).first() is None
    finally:
        db.close()


@pytest.mark.parametrize("status,allowed", [("pending", True), ("approved", True), ("rejected", False), ("suspended", False)])
def test_only_active_organizations_can_change_data(client, status, allowed):
    settings.auto_approve = False
    register(client, "state@example.org")
    set_status("state@example.org", status)
    cookies = {"furfund_session": session_for(client, "state@example.org")}
    response = client.post("/admin/animals", data={"csrf_token": "x", "name": "Luna", "species": "Cat"}, cookies=cookies)
    assert response.status_code == (303 if allowed else 403)
    db = db_session()
    try:
        assert bool(db.exec(select(Animal)).first()) is allowed
    finally:
        db.close()


def test_suspended_organization_cannot_edit_or_publish_existing_story(client):
    register(client, "susp@example.org")
    _, story_id, _ = make_story("susp@example.org", "susp-story")
    set_status("susp@example.org", "suspended")
    cookies = {"furfund_session": session_for(client, "susp@example.org")}
    for path, data in [(f"/admin/stories/{story_id}/edit", {"title": "x", "body": "y"}),
                       (f"/admin/stories/{story_id}/updates", {"body": "y"}),
                       (f"/admin/stories/{story_id}/unpublish", {})]:
        assert client.post(path, data={"csrf_token": "x", **data}, cookies=cookies).status_code == 403


def test_non_operators_cannot_use_operator_routes(client):
    settings.operator_emails = set()
    register(client, "plain@example.org")
    cookies = {"furfund_session": session_for(client, "plain@example.org")}
    assert client.get("/operator", cookies=cookies).status_code == 403
    assert client.post("/operator/organizations/1/approve", data={"csrf_token": "x"}, cookies=cookies).status_code == 403
    client.cookies.clear()
    assert client.get("/operator").status_code == 401


def test_private_pages_require_login_and_forged_session_is_rejected(client):
    assert client.get("/admin").status_code == 401
    assert client.get("/admin", cookies={"furfund_session": "forged.value.here"}).status_code == 401


# ---------- injection / traversal ----------
def test_user_content_is_escaped_in_every_language(client):
    settings.auto_approve = True
    register(client, "xss@example.org")
    make_story("xss@example.org", "xss-story")
    for code in LANGUAGES:
        client.cookies.set("lang", code)
        for path in ("/", "/stories/xss-story"):
            body = client.get(path).text
            assert "<script>alert" not in body
            assert "&lt;script&gt;" in body or path == "/"


def test_sql_injection_attempts_do_not_log_in_or_leak(client):
    register(client, "sqli@example.org")
    response = client.post("/login", data={"csrf_token": "x", "email": "' OR '1'='1", "password": "' OR '1'='1"})
    assert response.status_code == 303 and response.headers["location"] == "/login?error=1"
    assert "furfund_session" not in response.cookies
    assert client.get("/stories/' OR 1=1 --").status_code == 404


def test_login_failure_is_identical_for_unknown_and_wrong_password(client):
    register(client, "known@example.org")
    unknown = client.post("/login", data={"csrf_token": "x", "email": "nobody@example.org", "password": "whatever-123456"})
    wrong = client.post("/login", data={"csrf_token": "x", "email": "known@example.org", "password": "wrong-password-123"})
    assert (unknown.status_code, unknown.headers["location"]) == (wrong.status_code, wrong.headers["location"])
    assert "set-cookie" not in unknown.headers and "furfund_session" not in wrong.cookies


@pytest.mark.parametrize("path", ["/uploads/../app/main.py", "/uploads/%2e%2e/app/main.py", "/static/../main.py",
                                  "/static/%2e%2e/config.py", "/uploads/..%2f..%2fetc/passwd"])
def test_path_traversal_is_rejected(client, path):
    response = client.get(path)
    assert response.status_code in (400, 404)
    assert "FastAPI" not in response.text


def test_decompression_bomb_is_a_clean_400(client, monkeypatch):
    register(client, "bomb@example.org")
    db = db_session()
    try:
        org = db.exec(select(Organization)).first()
        db.add(Animal(organization_id=org.id, slug="bomb-cat", name="Cat", species="Cat"))
        db.commit()
        animal_id = db.exec(select(Animal)).first().id
    finally:
        db.close()
    monkeypatch.setattr(Image, "MAX_IMAGE_PIXELS", 10)
    cookies = {"furfund_session": session_for(client, "bomb@example.org")}
    response = client.post(f"/admin/animals/{animal_id}/photo", data={"csrf_token": "x"}, cookies=cookies,
                           files={"photo": ("p.png", png_bytes((100, 100)), "image/png")})
    assert response.status_code == 400


# ---------- language preference ----------
def test_language_choice_survives_login_and_logout(client):
    client.cookies.set("lang", "fr")
    register(client, "lang@example.org")
    client.post("/logout", data={"csrf_token": "x"})
    assert client.cookies.get("lang") == "fr"
    assert '<html lang="fr"' in client.get("/").text


# ---------- accessibility basics ----------
class A11y(HTMLParser):
    def __init__(self):
        super().__init__()
        self.h1 = 0
        self.main = 0
        self.skip = False
        self.problems = []
        self.label_depth = 0
        self.ids_with_label = set()
        self.fields = []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "h1":
            self.h1 += 1
        if tag == "main":
            self.main += 1
        if tag == "a" and a.get("class") == "skip-link":
            self.skip = True
        if tag == "label":
            self.label_depth += 1
            if a.get("for"):
                self.ids_with_label.add(a["for"])
        if tag == "img" and "alt" not in a:
            self.problems.append("img without alt")
        if tag in ("input", "select", "textarea") and a.get("type") != "hidden":
            self.fields.append((self.label_depth > 0, a.get("id"), a.get("aria-label")))

    def handle_endtag(self, tag):
        if tag == "label":
            self.label_depth -= 1


@pytest.mark.parametrize("code", list(LANGUAGES))
def test_pages_have_landmarks_labels_alt_text_and_single_h1(client, code):
    register(client, "a11y@example.org")
    set_status("a11y@example.org", "approved")
    make_story("a11y@example.org", "a11y-story")
    client.cookies.set("lang", code)
    client.cookies.set("furfund_session", session_for(client, "a11y@example.org"))
    for path in ["/", "/login", "/register", "/about", "/stories/a11y-story", "/admin", "/nope"]:
        parser = A11y()
        parser.feed(client.get(path, headers={"Accept": "text/html"}).text)
        assert parser.h1 == 1, (code, path, "h1 count")
        assert parser.main == 1 and parser.skip, (code, path)
        assert not parser.problems, (code, path, parser.problems)
        for inside_label, field_id, aria in parser.fields:
            assert inside_label or aria or field_id in parser.ids_with_label, (code, path, "unlabeled field")
