from datetime import timedelta

from sqlmodel import Session, select

from app.config import settings
from app.database import get_session
from app.main import app
from app.models import Animal, DonorReport, Organization, Story, utcnow
from app.security import make_session_token


def make_public_story(client, email="shelter@example.org"):
    db = next(app.dependency_overrides[get_session]())
    try:
        org = Organization(slug="safe-shelter", name="Safe Shelter", legal_name="Safe Shelter Legal", city="Example City", country="Example Country", email=email, password_hash="not-used", registration_number="REG-123", registry_name="Public Register", registry_url="https://registry.example.org", bank_display_name="Safe Shelter Legal", payment_info="Fictional transfer instructions", status="approved")
        db.add(org)
        db.commit()
        db.refresh(org)
        animal = Animal(organization_id=org.id, slug="safe-animal", name="Milo", species="Dog")
        db.add(animal)
        db.commit()
        db.refresh(animal)
        story = Story(organization_id=org.id, animal_id=animal.id, slug="safe-story", title="Milo's story", body="Original text", published=True)
        db.add(story)
        db.commit()
        db.refresh(story)
        return org.id, story.id
    finally:
        db.close()


def test_public_story_shows_warning_and_report_form_in_five_languages(client):
    make_public_story(client)
    for language in ("en", "pt", "es", "fr", "de"):
        response = client.get("/stories/safe-story", cookies={"lang": language})
        assert response.status_code == 200
        assert "donor_warning" not in response.text
        assert "safe-help" in response.text
        assert "report-box" in response.text
        assert "REG-123" in response.text


def test_distinct_name_mismatch_reports_trigger_review_and_hide_payment(client, monkeypatch):
    organization_id, _ = make_public_story(client)
    monkeypatch.setattr(settings, "report_threshold", 2)
    first = client.post("/stories/safe-story/report", data={"reason": "name_mismatch", "note": ""}, headers={"user-agent": "browser-one"})
    assert first.status_code == 303
    db = next(app.dependency_overrides[get_session]())
    try:
        assert db.get(Organization, organization_id).status == "approved"
    finally:
        db.close()
    second = client.post("/stories/safe-story/report", data={"reason": "name_mismatch", "note": ""}, headers={"user-agent": "browser-two"})
    assert second.status_code == 303
    db = next(app.dependency_overrides[get_session]())
    try:
        assert db.get(Organization, organization_id).status == "under_review"
        assert len(db.exec(select(DonorReport)).all()) == 2
    finally:
        db.close()
    page = client.get("/stories/safe-story")
    assert "under review" in page.text.lower()
    assert "Before you pay:" in page.text
    assert "Fictional transfer instructions" not in page.text


def test_same_reporter_hash_does_not_count_twice_and_old_reports_expire(client, monkeypatch):
    organization_id, story_id = make_public_story(client)
    monkeypatch.setattr(settings, "report_threshold", 2)
    db = next(app.dependency_overrides[get_session]())
    try:
        db.add(DonorReport(organization_id=organization_id, story_id=story_id, reason="name_mismatch", client_hash="old-hash", created_at=utcnow() - timedelta(days=31)))
        db.commit()
    finally:
        db.close()
    client.post("/stories/safe-story/report", data={"reason": "name_mismatch"}, headers={"user-agent": "same-browser"})
    client.post("/stories/safe-story/report", data={"reason": "name_mismatch"}, headers={"user-agent": "same-browser"})
    db = next(app.dependency_overrides[get_session]())
    try:
        assert db.get(Organization, organization_id).status == "approved"
    finally:
        db.close()
    client.post("/stories/safe-story/report", data={"reason": "name_mismatch"}, headers={"user-agent": "different-browser"})
    db = next(app.dependency_overrides[get_session]())
    try:
        assert db.get(Organization, organization_id).status == "under_review"
    finally:
        db.close()


def test_report_table_has_no_mutation_routes():
    methods = {(route.path, method) for route in app.routes for method in getattr(route, "methods", set())}
    assert not any(path.startswith("/reports") and method in {"PUT", "PATCH", "DELETE"} for path, method in methods)

