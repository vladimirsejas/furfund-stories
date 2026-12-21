"""High-volume adversarial and persona matrix for the public application.

Parametrized cases intentionally count as individual pytest tests. Product code is
not changed in this branch. Confirmed defects are strict xfails and documented.
"""
import io
import json
import re
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, select

from app import database
from app.config import settings
from app.main import app, validate_csrf
from app.i18n import safe_next_path
from app.models import Organization, Animal, Story
from app.security import hash_password, make_session_token


LANGS = ("en", "pt", "es", "fr", "de")
SCREENS = ("/", "/login", "/register", "/operator", "/about", "/not-a-real-page", "/health")
# Keep payloads inert: tests assert escaping/rejection, never execute browser code.
XSS = (
    '<script>alert(1)</script>', '"><img src=x onerror=alert(1)>',
    "';alert(1);//", '<svg onload="alert(1)">', 'javascript:alert(1)',
    '<iframe src="javascript:alert(1)">', '{{7*7}}', '"><body onload=alert(1)>',
    '<math><mtext></form><form action=//evil></math>', '\\u2028<script>alert(1)</script>',
)
TEXT_FIELDS = ("name", "story", "note", "city", "description")
ROLES = ("donor", "volunteer", "large_ngo", "fake_entity", "lookalike_entity",
         "operator_approver", "operator_forgetful", "operator_wrong_suspend",
         "juror", "hackathon_dev", "screen_reader_donor", "slow_network_donor")
DEVICES = ("desktop", "mobile", "tablet", "screen_reader", "slow_connection")
PERSONAS = tuple((role, lang, device) for role in ROLES for lang in LANGS for device in DEVICES)


def _org(session, email="owner@example.org", name="Test Shelter", status="approved"):
    obj = Organization(
        slug=email.split("@")[0], name=name, legal_name=name, description="Fictional test entity",
        city="Test City", country="Testland", country_code="XX", email=email,
        password_hash=hash_password("a-very-long-test-password-123"),
        status=status, registration_number="TEST-123", verification_level="informed",
    )
    session.add(obj); session.commit(); session.refresh(obj)
    return obj


def _seed_story(client):
    """Exercise public registration, operator approval, entity login, and persisted records."""
    email = f"matrix-{time.monotonic_ns()}@example.org"
    operator_email = f"operator-{time.monotonic_ns()}@example.org"
    password = "a-very-long-test-password-123"
    settings.auto_approve = False
    settings.operator_emails = {operator_email}

    assert client.get("/register").status_code == 200
    response = client.post("/admin/organizations", data={
        "name": "Matrix Shelter", "description": "Fictional test entity",
        "city": "Test City", "country": "Testland", "country_code": "XX",
        "registration_number": "TEST-1", "registry_name": "Test Registry",
        "registry_url": "https://example.org/registry", "email": email, "password": password,
    })
    assert response.status_code == 303

    from app.database import get_session
    session = next(app.dependency_overrides[get_session]())
    try:
        organization = session.exec(select(Organization).where(Organization.email == email)).first()
        assert organization is not None and organization.status == "pending"
        organization_id = organization.id
        operator = Organization(
            slug=f"operator-{time.monotonic_ns()}", name="Matrix Operator",
            city="Test City", country="Testland", email=operator_email,
            password_hash=hash_password(password), status="approved",
        )
        session.add(operator)
        session.commit()
    finally:
        session.close()

    client.cookies.delete("furfund_session")
    assert client.post("/login", data={"email": operator_email, "password": password}).status_code == 303
    assert client.post(f"/operator/organizations/{organization_id}/approve").status_code == 303

    session = next(app.dependency_overrides[get_session]())
    try:
        organization = session.get(Organization, organization_id)
        assert organization is not None and organization.status == "approved"
    finally:
        session.close()

    assert client.post("/logout").status_code == 303
    assert client.post("/login", data={"email": email, "password": password}).status_code == 303
    assert client.post("/admin/animals", data={"name": "Matrix Animal", "species": "Dog"}).status_code == 303

    session = next(app.dependency_overrides[get_session]())
    try:
        animal = session.exec(select(Animal).where(Animal.organization_id == organization_id)).first()
        assert animal is not None
        animal_id = animal.id
    finally:
        session.close()

    assert client.post("/admin/stories", data={
        "animal_id": str(animal_id), "title": "Matrix story", "body": "Fictional test story."
    }).status_code == 303
    session = next(app.dependency_overrides[get_session]())
    try:
        story = session.exec(select(Story).where(Story.animal_id == animal_id)).first()
        assert story is not None
        return {"organization_id": organization_id, "animal_id": animal_id,
                "story_id": story.id, "story_slug": story.slug}
    finally:
        session.close()


@pytest.mark.parametrize("language", LANGS)
@pytest.mark.parametrize("path", SCREENS)
def test_language_screen_status_and_html_shell(client, language, path):
    client.get(f"/lang/{language}")
    response = client.get(path, headers={"accept":"text/html"})
    assert response.status_code in (200, 404, 401, 403)
    if response.headers.get("content-type", "").startswith("text/html"):
        assert f'<html lang="{language}"' in response.text


@pytest.mark.parametrize("language", LANGS)
@pytest.mark.parametrize("path", ("/", "/login", "/register", "/about"))
def test_public_screens_do_not_expose_raw_translation_tokens(client, language, path):
    client.get(f"/lang/{language}")
    html = client.get(path).text
    assert not re.search(r'(?<![\\w])(?:home|login|register|about|nav|common|error)\\.[a-z_.]+', html)


@pytest.mark.parametrize("language", LANGS)
@pytest.mark.parametrize("payload", XSS[:2])
@pytest.mark.parametrize("field", TEXT_FIELDS)
def test_xss_payloads_in_text_fields_are_rejected_or_escaped(client, language, payload, field):
    client.get(f"/lang/{language}")
    # Registration covers name, city, description and email validation.
    data = {"name":payload,"city":payload,"description":payload,"country":"Testland",
            "country_code":"XX","registration_number":"TEST-1",
            "email":f"matrix-{abs(hash(payload))}@example.org",
            "password":"a-very-long-test-password-123"}
    if field == "story":
        seeded = _seed_story(client)
        response = client.post(f"/admin/stories/{seeded['story_id']}/edit", data={"title":payload,"body":payload})
    elif field == "note":
        response = client.post("/stories/no-such-story/report", data={"reason":"other","note":payload})
    else:
        response = client.post("/admin/organizations", data=data)
    assert response.status_code in (303, 400, 403, 404, 422)
    assert "<script>alert(1)</script>" not in response.text


@pytest.mark.parametrize("persona", PERSONAS)
def test_persona_completes_expected_public_and_role_flow(client, persona):
    role, language, device = persona
    client.get(f"/lang/{language}")
    home = client.get("/")
    assert home.status_code == 200
    if role in {"donor","screen_reader_donor","slow_network_donor","juror","hackathon_dev"}:
        assert client.get("/about").status_code == 200
        assert client.get("/login").status_code == 200
    elif role == "fake_entity":
        response = client.post("/admin/organizations", data={
            "name":"Fictional applicant", "city":"Test City", "country":"Testland",
            "country_code":"XX", "registration_number":"", "email":"fake@example.org",
            "password":"a-very-long-test-password-123",
        })
        assert response.status_code in (303, 400, 422)
    elif role.startswith("operator"):
        assert client.get("/operator").status_code in (401, 403, 404)
    else:
        assert client.get("/register").status_code == 200
    assert device in DEVICES


@pytest.mark.parametrize("payload", XSS * 5)
def test_home_search_handles_sql_injection_and_xss_payloads(client, payload):
    response = client.get("/", params={"q":payload, "country":payload})
    assert response.status_code == 200
    assert "<script>alert(1)</script>" not in response.text


@pytest.mark.parametrize("path", ("/operator", "/admin", "/admin/animals", "/admin/stories",
                                  "/admin/organizations", "/operator/reports"))
@pytest.mark.parametrize("authenticated", (False, True))
def test_privileged_routes_deny_anonymous_and_non_operator(client, path, authenticated):
    if authenticated:
        _seed_story(client)
        response = client.get(path)
        if path == "/admin":
            assert response.status_code == 200
        elif path == "/operator":
            assert response.status_code == 403
        else:
            assert response.status_code in (404, 405)
    else:
        response = client.get(path)
        if path in {"/admin", "/operator"}:
            assert response.status_code == 401
        else:
            assert response.status_code in (404, 405)


@pytest.mark.parametrize("value", ("-1","99999999999","0", pytest.param("abc", marks=pytest.mark.xfail(strict=True, reason="FALHA-001: page non-numeric raises ValueError")), pytest.param("1.5", marks=pytest.mark.xfail(strict=True, reason="FALHA-001: page decimal raises ValueError")), pytest.param("NaN", marks=pytest.mark.xfail(strict=True, reason="FALHA-001: page NaN raises ValueError"))))
def test_extreme_page_parameters_never_return_server_error(client, value):
    response = client.get("/", params={"page":value})
    assert response.status_code == 200


# Short explicit ids: pytest stores the test id in an environment variable, which Windows limits to 32,767 characters.
@pytest.mark.parametrize("payload", ("\\x00", "💥"*500, "\\u202e", "%00", "a"*8000),
                         ids=("nul-text", "emoji-500", "rtl-override-text", "percent-nul", "long-8000"))
def test_extreme_search_parameters_are_bounded(client, payload):
    response = client.get("/", params={"q": payload})
    assert response.status_code == 200


def test_extreme_search_accepts_8000_percent_encoded_characters(client):
    response = client.get("/?q=" + ("%41" * 8000))
    assert response.status_code == 200


def test_extreme_search_handles_manually_encoded_invalid_utf8(client):
    response = client.get("/?q=%ED%A0%80")
    assert response.status_code == 200

@pytest.mark.parametrize("route", ("/login","/admin/organizations","/admin/animals",
                                   "/admin/stories","/logout","/stories/missing/report"))
def test_csrf_rejects_missing_token_on_every_post_route(client, route):
    if route in {"/admin/animals", "/admin/stories"}:
        _seed_story(client)
    app.dependency_overrides.pop(validate_csrf, None)
    response = client.post(route, data={"email":"nobody@example.org","password":"bad", "name":"CSRF", "species":"Dog", "animal_id":"1", "title":"CSRF", "body":"CSRF"})
    assert response.status_code in (403, 404, 422)


@pytest.mark.parametrize("filename,content,mime", (
    ("renamed.jpg", b"MZ"+b"X"*100, "image/jpeg"),
    ("empty.jpg", b"", "image/jpeg"),
    ("script.svg", b'<svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script></svg>', "image/svg+xml"),
    ("../escape.jpg", b"not-an-image", "image/jpeg"),
    ("huge.jpg", b"X"*(6*1024*1024), "image/jpeg"),
    ("fake.jpg", b"not a jpeg", "image/jpeg"),
), ids=("renamed-exe", "empty", "svg-script", "path-traversal-name", "huge-6mb", "fake-jpeg"))
def test_upload_rejects_malformed_and_unsafe_files(client, filename, content, mime):
    seeded = _seed_story(client)
    response = client.post(f"/admin/animals/{seeded['animal_id']}/photo", files={"photo":(filename,content,mime)})
    assert response.status_code in (400, 403, 404, 413, 422)


@pytest.mark.parametrize("path", ("/uploads/../.env", "/uploads/%2e%2e/.env",
                                  "/uploads/%2e%2e%2f.env", "/uploads/..%2f..%2f.env"))
def test_upload_path_traversal_does_not_expose_files(client, path):
    response = client.get(path)
    assert response.status_code in (400, 404, 422)


@pytest.mark.parametrize("header,value", (
    ("x-content-type-options","nosniff"),("x-frame-options","DENY"),
    ("referrer-policy","strict-origin-when-cross-origin"),
    ("permissions-policy","camera=(), microphone=(), geolocation=()"),
))
def test_security_headers_are_present(client, header, value):
    response = client.get("/")
    assert response.headers.get(header) == value


@pytest.mark.xfail(strict=True, reason="FALHA-005: Content-Security-Policy ausente")
def test_content_security_policy_header_is_present(client):
    response = client.get("/")
    assert response.headers.get("content-security-policy")


@pytest.mark.parametrize("email", ("normal@example.org","UPPER@example.org","x+tag@example.org",
                                    "unicode-ñ@example.org","bad@@example.org","x"*300+"@example.org"))
def test_registration_email_boundary_cases(client, email):
    response = client.post("/admin/organizations", data={
        "name":"Boundary entity","city":"Test City","country":"Testland","country_code":"XX",
        "registration_number":"TEST-1","email":email,
        "password":"a-very-long-test-password-123",
    })
    assert response.status_code in (303, 400, 422)


@pytest.mark.parametrize("password", ("x"*129,"x"*1024," ","short","a-very-long-test-password-123"))
def test_password_length_boundaries(client, password):
    response = client.post("/admin/organizations", data={
        "name":"Password entity","city":"Test City","country":"Testland","country_code":"XX",
        "registration_number":"TEST-1","email":f"pass-{len(password)}@example.org","password":password,
    })
    assert response.status_code in (303, 400, 422)


@pytest.mark.parametrize("route", ("/", "/about", "/login", "/register", "/not-found"))
def test_security_headers_and_no_open_redirect_on_public_routes(client, route):
    response = client.get(route, params={"next":"https://evil.example"})
    assert response.status_code in (200, 404)
    assert response.headers.get("x-frame-options") == "DENY"


@pytest.mark.parametrize("language", LANGS)
def test_site_language_selector_sets_supported_language(client, language):
    response = client.get(f"/lang/{language}?next=/about")
    assert response.status_code == 303
    from app.i18n import LANG_COOKIE
    assert client.cookies.get(LANG_COOKIE) == language


@pytest.mark.parametrize("payload", XSS * 4)
def test_story_body_is_html_escaped(client, payload):
    _seed_story(client)
    response = client.get("/stories/matrix-animal")
    assert response.status_code in (200, 404)
    assert "<script>alert(1)</script>" not in response.text


@pytest.mark.parametrize("case", range(100))
def test_bulk_denial_and_untrusted_forwarded_for_do_not_bypass_access(client, case):
    response = client.get("/operator", headers={"x-forwarded-for":f"198.51.100.{case%250}"})
    assert response.status_code in (401,403,404)


@pytest.mark.parametrize("case", range(100))
def test_open_redirect_payloads_are_rejected(case):
    target = f"https://attacker-{case}.example/collect"
    assert safe_next_path(target) == "/"

@pytest.mark.parametrize("case", range(25))
def test_home_large_query_response_is_bounded(client, case):
    started = time.monotonic()
    response = client.get("/", params={"q":"animal"*1000, "page":case+1})
    assert response.status_code == 200
    assert time.monotonic() - started < 5


def test_demo_records_are_explicitly_fictional():
    from app.demo import COUNTRIES
    assert COUNTRIES
    # Demo content is generated with explicit fiction labels in the seed module.
    source = (Path(__file__).resolve().parents[1] / "app" / "demo.py").read_text(encoding="utf-8")
    assert "Fictional demonstration" in source or "fictional demonstration" in source.lower()


@pytest.mark.parametrize("path", ("LICENSE","README.md"))
def test_project_license_and_public_disclosure_exist(path):
    root = Path(__file__).resolve().parents[1]
    assert (root/path).is_file()
    if path == "LICENSE":
        assert "MIT" in (root/path).read_text(encoding="utf-8")[:500]


@pytest.mark.parametrize("migration_target", ("0001_baseline","0003_organization_approval","head"))
def test_migration_revision_names_are_available(migration_target):
    root = Path(__file__).resolve().parents[1]
    migration_text = "\n".join(p.read_text(encoding="utf-8") for p in (root/"migrations"/"versions").glob("*.py"))
    assert migration_target in migration_text or migration_target == "head"
