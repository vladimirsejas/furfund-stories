from datetime import timedelta

from sqlmodel import select

from app.config import settings
from app.database import get_session
from app.main import app, report_warning_level
from app.models import Animal, DonorReport, Organization, Story, utcnow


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
    legal_name_labels = {
        "en": "Legal name of the organization",
        "pt": "Nome legal da entidade",
        "es": "Nombre legal de la entidad",
        "fr": "Dénomination légale de l’organisation",
        "de": "Rechtlicher Name der Organisation",
    }
    for language, legal_name_label in legal_name_labels.items():
        response = client.get("/stories/safe-story", cookies={"lang": language})
        assert response.status_code == 200
        assert "donor_warning" not in response.text
        assert "safe-help" in response.text
        assert "report-box" in response.text
        assert legal_name_label in response.text
        assert "REG-123" in response.text


def _report(client, user_agent="browser-one", forwarded_for=None):
    headers = {"user-agent": user_agent}
    if forwarded_for:
        headers["x-forwarded-for"] = forwarded_for
    return client.post("/stories/safe-story/report", data={"reason": "name_mismatch", "note": ""}, headers=headers)


def _report_hashes():
    db = next(app.dependency_overrides[get_session]())
    try:
        return db.exec(select(DonorReport.client_hash).distinct()).all()
    finally:
        db.close()


def test_same_person_repeated_reports_produce_one_distinct_hash(client, monkeypatch):
    make_public_story(client)
    monkeypatch.setattr(settings, "report_threshold", 2)
    assert _report(client, "browser-one").status_code == 303
    assert _report(client, "browser-one").status_code == 303
    assert len(_report_hashes()) == 1
    db = next(app.dependency_overrides[get_session]())
    try:
        assert db.exec(select(Organization)).first().status == "approved"
    finally:
        db.close()


def test_same_ip_different_user_agents_is_one_hash_and_does_not_trigger_review(client, monkeypatch):
    make_public_story(client)
    monkeypatch.setattr(settings, "report_threshold", 2)
    assert _report(client, "browser-one").status_code == 303
    assert _report(client, "browser-two").status_code == 303
    assert len(_report_hashes()) == 1
    db = next(app.dependency_overrides[get_session]())
    try:
        assert db.exec(select(Organization)).first().status == "approved"
    finally:
        db.close()


def test_trusted_proxy_hop_gives_distinct_reporters_and_a_warning_without_hiding_anything(client, monkeypatch):
    organization_id, _ = make_public_story(client)
    monkeypatch.setattr(settings, "report_threshold", 2)
    monkeypatch.setattr(settings, "trusted_proxy_hops", 1)
    # The left-most entry is forged by the visitor; only the right-most one (added by our proxy) counts.
    assert _report(client, "same-browser", "forged-1, 198.51.100.10").status_code == 303
    assert _report(client, "same-browser", "forged-2, 198.51.100.10").status_code == 303
    assert len(_report_hashes()) == 1
    assert _report(client, "same-browser", "forged-3, 198.51.100.11").status_code == 303
    db = next(app.dependency_overrides[get_session]())
    try:
        assert db.get(Organization, organization_id).status == "approved"
        assert len(db.exec(select(DonorReport.client_hash).distinct()).all()) == 2
        assert report_warning_level(db, organization_id) == "yellow"
    finally:
        db.close()
    page = client.get("/stories/safe-story")
    assert page.status_code == 200
    assert "report-warning-yellow" in page.text
    assert "Attention: recent reports" in page.text
    assert "payment-info" in page.text


def test_warning_levels_never_hide_payment_and_archive_clears_them(client, monkeypatch):
    organization_id, story_id = make_public_story(client)
    monkeypatch.setattr(settings, "report_threshold", 2)
    db = next(app.dependency_overrides[get_session]())
    try:
        for number in range(4):
            db.add(DonorReport(organization_id=organization_id, story_id=story_id, reason="suspicious", client_hash=f"h{number}"))
        db.commit()
        assert report_warning_level(db, organization_id) == "red"
        first = db.exec(select(DonorReport)).first().id
    finally:
        db.close()
    page = client.get("/stories/safe-story").text
    assert "report-warning-red" in page and "payment-info" in page and "Alert: many recent reports" in page
    assert "4" not in page.split("report-warning-red")[1].split("</aside>")[0]
    settings.operator_emails = {"op@example.org"}
    try:
        db = next(app.dependency_overrides[get_session]())
        op = Organization(slug="op", name="Op", legal_name="Op", city="c", country="c", email="op@example.org", password_hash="x", registration_number="1", status="approved")
        db.add(op)
        db.commit()
        db.refresh(op)
        from app.security import make_session_token
        token = make_session_token(op.id)
        db.close()
        response = client.post(f"/operator/reports/{first}/archive", data={"csrf_token": "x"}, cookies={"furfund_session": token})
        assert response.status_code == 303
    finally:
        settings.operator_emails = set()
    db = next(app.dependency_overrides[get_session]())
    try:
        assert report_warning_level(db, organization_id) is None
        assert db.get(Organization, organization_id).status == "approved"
    finally:
        db.close()
    assert "report-warning" not in client.get("/stories/safe-story").text


def test_five_reports_per_ip_per_day_are_rate_limited_even_with_different_agents(client):
    make_public_story(client)
    for number in range(5):
        assert _report(client, f"browser-{number}").status_code == 303
    assert _report(client, "browser-six").status_code == 429
    assert len(_report_hashes()) == 1


def test_old_reports_expire_from_the_distinct_hash_window(client, monkeypatch):
    organization_id, story_id = make_public_story(client)
    monkeypatch.setattr(settings, "report_threshold", 2)
    db = next(app.dependency_overrides[get_session]())
    try:
        db.add(DonorReport(organization_id=organization_id, story_id=story_id, reason="name_mismatch", client_hash="old-hash", created_at=utcnow() - timedelta(days=31)))
        db.commit()
    finally:
        db.close()
    _report(client)
    db = next(app.dependency_overrides[get_session]())
    try:
        assert db.get(Organization, organization_id).status == "approved"
    finally:
        db.close()


def test_report_table_has_no_mutation_routes():
    methods = {(route.path, method) for route in app.routes for method in getattr(route, "methods", set())}
    assert not any(path.startswith("/reports") and method in {"PUT", "PATCH", "DELETE"} for path, method in methods)
