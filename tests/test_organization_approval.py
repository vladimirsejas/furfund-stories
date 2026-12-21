import json
from pathlib import Path

import pytest
from sqlmodel import select

from app.config import settings
from app.database import get_session
from app.i18n import LANGUAGES, TRANSLATIONS
from app.main import app
from app.validators import valid_cnpj
from app.models import Organization, Story, Animal, AuditEvent
from app.security import make_session_token


def register(client, email="pending@example.org", country_code="XX", number="REG-001"):
    return client.post("/admin/organizations", data={
        "name": "Animal Care", "legal_name": "Animal Care Legal", "description": "Care",
        "city": "Lisbon", "country": "Portugal", "country_code": country_code,
        "registration_number": number,
        "registry_name": "Public Registry" if country_code == "XX" else "",
        "registry_url": "https://registry.example.org" if country_code == "XX" else "",
        "bank_display_name": "Animal Care", "payment_info": "Direct bank transfer",
        "email": email, "password": "a-secure-password-123",
    }, follow_redirects=False)


def session_for(client, email):
    db = next(app.dependency_overrides[get_session]())
    try:
        org = db.exec(select(Organization).where(Organization.email == email)).first()
        return make_session_token(org.id)
    finally:
        db.close()


def test_new_organization_is_pending_and_hidden(client):
    settings.auto_approve = False
    assert register(client).status_code == 303
    db = next(app.dependency_overrides[get_session]())
    try:
        org = db.exec(select(Organization)).first()
        assert org.status == "pending"
        animal = Animal(organization_id=org.id, slug="pending-cat", name="Cat", species="Cat")
        db.add(animal)
        db.commit()
        db.refresh(animal)
        db.add(Story(organization_id=org.id, animal_id=animal.id, slug="pending-story",
                     title="Pending", body="Not public", published=True))
        db.commit()
    finally:
        db.close()
    assert "Animal Care" not in client.get("/").text
    assert client.get("/stories/pending-story").status_code == 404
    assert client.get("/admin").status_code == 200
    settings.auto_approve = True


def test_operator_allowlist_and_approval_visibility(client):
    settings.auto_approve = False
    register(client, "operator@example.org")
    operator_token = session_for(client, "operator@example.org")
    settings.operator_emails = {"operator@example.org"}
    assert client.get("/operator", cookies={"furfund_session": operator_token}).status_code == 200
    settings.operator_emails = {"someone-else@example.org"}
    assert client.get("/operator", cookies={"furfund_session": operator_token}).status_code == 403
    settings.operator_emails = {"operator@example.org"}
    db = next(app.dependency_overrides[get_session]())
    try:
        org = db.exec(select(Organization).where(Organization.email == "operator@example.org")).first()
        org.status = "pending"
        db.add(org)
        db.commit()
        db.add(Animal(organization_id=org.id, slug="operator-cat", name="Cat", species="Cat"))
        db.commit()
        animal = db.exec(select(Animal).where(Animal.slug == "operator-cat")).first()
        db.add(Story(organization_id=org.id, animal_id=animal.id, slug="operator-story",
                     title="Public after approval", body="Story", published=True))
        db.commit()
        org_id = org.id
    finally:
        db.close()
    response = client.post(f"/operator/organizations/{org_id}/approve", data={"csrf_token": "test"},
                           cookies={"furfund_session": operator_token}, follow_redirects=False)
    assert response.status_code == 303
    assert client.get("/stories/operator-story").status_code == 200
    db = next(app.dependency_overrides[get_session]())
    try:
        org = db.get(Organization, org_id)
        assert org.status == "approved" and org.verification_level == "informed" and org.checked_at is None
        assert db.exec(select(AuditEvent).where(AuditEvent.organization_id == org_id)).all()
    finally:
        db.close()
    client.post(f"/operator/organizations/{org_id}/check", data={"csrf_token": "test"}, cookies={"furfund_session": operator_token})
    db = next(app.dependency_overrides[get_session]())
    try:
        org = db.get(Organization, org_id)
        assert org.verification_level == "checked" and org.checked_at is not None
    finally:
        db.close()
    client.post(f"/operator/organizations/{org_id}/uncheck", data={"csrf_token": "test"}, cookies={"furfund_session": operator_token})
    db = next(app.dependency_overrides[get_session]())
    try:
        org = db.get(Organization, org_id)
        assert org.verification_level == "informed" and org.checked_at is None
    finally:
        db.close()
    settings.operator_emails = set()
    settings.auto_approve = True


@pytest.mark.parametrize("decision", ["reject", "suspend"])
def test_reject_and_suspend_are_non_public_statuses(client, decision):
    settings.auto_approve = False
    register(client, f"{decision}@example.org")
    token = session_for(client, f"{decision}@example.org")
    settings.operator_emails = {f"{decision}@example.org"}
    db = next(app.dependency_overrides[get_session]())
    try:
        org = db.exec(select(Organization)).first()
        org.status = "approved"
        db.add(org)
        db.add(Animal(organization_id=org.id, slug=f"{decision}-animal", name="Cat", species="Cat"))
        db.commit()
        animal = db.exec(select(Animal).where(Animal.slug == f"{decision}-animal")).first()
        db.add(Story(organization_id=org.id, animal_id=animal.id, slug=f"{decision}-story",
                     title="Story", body="Body", published=True))
        db.commit()
        oid = org.id
    finally:
        db.close()
    client.post(f"/operator/organizations/{oid}/{decision}", data={"csrf_token": "x"},
                cookies={"furfund_session": token})
    assert client.get(f"/stories/{decision}-story").status_code == 404
    settings.operator_emails = set()
    settings.auto_approve = True


@pytest.mark.parametrize("value", ["11222333000181", "11.222.333/0001-81"])
def test_valid_cnpj_with_or_without_punctuation(value):
    assert valid_cnpj(value)


@pytest.mark.parametrize("value", ["11222333000180", "11.222.333/0001-80", "11111111111111"])
def test_invalid_cnpj_with_or_without_punctuation(value):
    assert not valid_cnpj(value)


def test_country_rules_file_has_required_fields_and_unique_codes():
    path = Path(__file__).resolve().parents[1] / "app" / "data" / "country_rules.json"
    rules = json.loads(path.read_text(encoding="utf-8"))
    required = {"code", "name", "registry_label", "example", "registry_url", "bank_name_note", "verified_on"}
    optional = {"complaint_label", "complaint_url", "name_en", "registration_check", "payment_examples", "proof_kinds_first"}
    assert rules and all(required.issubset(set(rule)) and set(rule).issubset(required | optional) for rule in rules)
    assert len({rule["code"] for rule in rules}) == len(rules)
    assert {"BR", "XX"}.issubset({rule["code"] for rule in rules})


def test_auto_approve_and_demo_mode(client):
    settings.auto_approve = True
    assert register(client, "auto@example.org").status_code == 303
    db = next(app.dependency_overrides[get_session]())
    try:
        assert db.exec(select(Organization).where(Organization.email == "auto@example.org")).first().status == "approved"
    finally:
        db.close()
    settings.demo_mode = True
    from app.main import templates
    templates.env.globals["DEMO_MODE"] = True
    assert TRANSLATIONS["en"]["demo.notice"] in client.get("/", cookies={"lang": "en"}).text
    templates.env.globals["DEMO_MODE"] = False
    settings.demo_mode = False
    settings.auto_approve = True


def test_audit_events_have_no_mutation_routes():
    methods = {(route.path, method) for route in app.routes for method in getattr(route, "methods", set())}
    assert not any("audit_event" in path.lower() and method in {"PUT", "PATCH", "DELETE"} for path, method in methods)
    assert not any(path.startswith("/audit") for path, _ in methods)


def test_approval_migration_preserves_existing_organizations_as_approved():
    path = Path(__file__).resolve().parents[1] / "migrations" / "versions" / "0003_organization_approval.py"
    source = path.read_text(encoding="utf-8")
    assert 'server_default="approved"' in source
    assert 'with op.batch_alter_table("organization")' in source


def test_locale_keys_match_and_registration_error_is_translated():
    english = set(TRANSLATIONS["en"])
    for code in LANGUAGES:
        assert set(TRANSLATIONS[code]) == english
        assert TRANSLATIONS[code]["err.registration_invalid"].strip()


@pytest.mark.parametrize("unsafe_url", [
    "javascript:alert(1)",
    "JaVaScRiPt:alert(1)",
    "data:text/html,x",
    "http://exemplo.org",
    "ftp://x",
    "//evil.com",
    "",
])
def test_registration_rejects_non_https_registry_urls(client, unsafe_url):
    response = client.post("/admin/organizations", data={
        "name": "Unsafe Registry", "legal_name": "Unsafe Registry Legal",
        "description": "", "city": "Lisbon", "country": "Portugal",
        "country_code": "XX", "registry_name": "Public Registry",
        "registration_number": "REG-UNSAFE", "registry_url": unsafe_url,
        "email": "unsafe@example.org", "password": "a-secure-password-123",
    }, follow_redirects=False)
    assert response.status_code == 400
    assert TRANSLATIONS["en"]["err.registry_url_invalid"] in response.json()["detail"]


def test_registration_trims_and_accepts_valid_https_registry_url(client):
    response = client.post("/admin/organizations", data={
        "name": "Safe Registry", "legal_name": "Safe Registry Legal",
        "description": "", "city": "Lisbon", "country": "Portugal",
        "country_code": "XX", "registry_name": "Public Registry",
        "registration_number": "REG-SAFE", "registry_url": "  https://exemplo.org/reg  ",
        "email": "safe-registry@example.org", "password": "a-secure-password-123",
    }, follow_redirects=False)
    assert response.status_code == 303
    db = next(app.dependency_overrides[get_session]())
    try:
        organization = db.exec(select(Organization).where(Organization.email == "safe-registry@example.org")).first()
        assert organization.registry_url == "https://exemplo.org/reg"
    finally:
        db.close()


def test_operator_never_links_legacy_unsafe_registry_urls(client):
    settings.auto_approve = False
    register(client, "operator-safe@example.org")
    token = session_for(client, "operator-safe@example.org")
    settings.operator_emails = {"operator-safe@example.org"}
    db = next(app.dependency_overrides[get_session]())
    try:
        organization = db.exec(select(Organization).where(Organization.email == "operator-safe@example.org")).first()
        organization.registry_url = "JaVaScRiPt:alert(1)"
        db.add(organization)
        db.commit()
    finally:
        db.close()
    response = client.get("/operator", cookies={"furfund_session": token})
    assert response.status_code == 200
    assert 'href="JaVaScRiPt:alert(1)"' not in response.text
    assert "JaVaScRiPt:alert(1)" in response.text
    settings.operator_emails = set()
    settings.auto_approve = True


def test_every_country_registry_url_is_https_or_empty():
    path = Path(__file__).resolve().parents[1] / "app" / "data" / "country_rules.json"
    rules = json.loads(path.read_text(encoding="utf-8"))
    assert {"BR", "US", "PT", "MX", "FR", "DE", "CA", "XX"} <= {rule["code"] for rule in rules}
    for rule in rules:
        if rule["registry_url"]:
            assert rule["registry_url"].lower().startswith("https://")
