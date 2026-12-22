from pathlib import Path
from sqlmodel import SQLModel, Session, create_engine
from sqlalchemy.pool import StaticPool
from fastapi.testclient import TestClient

from app import database
from app.config import settings
from app.main import app, report_warning_level
from app.models import Organization, Animal, Story
from app.demo import seed_demo
from app.backup import export_backup, import_backup


def test_demo_seed_is_idempotent_and_creates_fictional_animals(tmp_path):
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    SQLModel.metadata.create_all(engine)
    uploads = tmp_path / "uploads"
    with Session(engine) as session:
        first = seed_demo(session, uploads)
        second = seed_demo(session, uploads)
        assert first >= 40
        assert second == 0
        assert len(session.exec(select(Organization)).all()) == 13  # 7 countries with rules + 6 other regions
        assert len(session.exec(select(Animal)).all()) == 73
        organizations = session.exec(select(Organization).order_by(Organization.id)).all()
        counts = [len(session.exec(select(Animal).where(Animal.organization_id == org.id)).all()) for org in organizations]
        assert counts == [40, 0] + [3] * 11
        assert all(org.status == "approved" for org in organizations)
        assert report_warning_level(session, organizations[2].id) == "yellow"
        assert report_warning_level(session, organizations[3].id) == "red"
        assert report_warning_level(session, organizations[0].id) is None
        assert any(not session.exec(select(Animal).where(Animal.organization_id == org.id)).all()
                   for org in session.exec(select(Organization)).all())
        assert all("fictional" in story.body.lower() for story in session.exec(select(Story)).all())
    assert list(uploads.glob("*.svg"))
    engine.dispose()


def test_backup_export_delete_restore_database_and_photos(tmp_path, monkeypatch):
    db = tmp_path / "furfund.sqlite3"
    uploads = tmp_path / "uploads"
    uploads.mkdir()
    image = uploads / "sample.svg"
    image.write_text("<svg/>", encoding="utf-8")
    engine = create_engine(f"sqlite:///{db}")
    SQLModel.metadata.create_all(engine)
    with Session(engine) as session:
        org = Organization(slug="backup-org", name="Backup Org", city="Test", country="Test",
                           email="backup@example.invalid", password_hash="x")
        session.add(org)
        session.commit()
    engine.dispose()
    monkeypatch.setattr(settings, "database_url", f"sqlite:///{db}")
    monkeypatch.setattr(settings, "upload_dir", uploads)
    archive = export_backup(tmp_path / "backup.zip")
    db.unlink()
    image.unlink()
    import_backup(archive)
    restored = create_engine(f"sqlite:///{db}")
    with Session(restored) as session:
        assert session.exec(select(Organization).where(Organization.slug == "backup-org")).first()
    assert image.read_text(encoding="utf-8") == "<svg/>"
    restored.dispose()


def test_home_300_stories_paginates_filters_and_searches(tmp_path, monkeypatch):
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    SQLModel.metadata.create_all(engine)
    org = Organization(slug="bulk-org", name="Bulk Fictional Org", city="Test City", country="Testland",
                       email="bulk@example.invalid", password_hash="x", status="approved")
    with Session(engine) as session:
        session.add(org)
        session.commit()
        session.refresh(org)
        for i in range(300):
            animal = Animal(organization_id=org.id, slug=f"bulk-animal-{i}", name=f"TestAnimal{i}",
                            species="Dog", photo_path="/static/images/mel.svg")
            session.add(animal)
            session.flush()
            session.add(Story(organization_id=org.id, animal_id=animal.id, slug=f"bulk-story-{i}",
                              title=f"Story {i}", body="Fictional test story.",
                              published=True))
        session.commit()

    def override_session():
        with Session(engine) as session:
            yield session
    app.dependency_overrides[database.get_session] = override_session
    try:
        with TestClient(app) as client:
            first = client.get("/")
            second = client.get("/?page=2")
            country = client.get("/?country=Testland")
            search = client.get("/?q=TestAnimal299")
            assert first.status_code == second.status_code == country.status_code == search.status_code == 200
            assert first.text.count('class="story-card"') == 12
            assert second.text.count('class="story-card"') == 12
            assert "TestAnimal299" in search.text
            assert "page=2" in first.text
            assert "Testland" in country.text
    finally:
        app.dependency_overrides.clear()
        engine.dispose()


from sqlmodel import select


def test_home_filter_translation_keys_match_in_all_five_languages():
    import json
    from pathlib import Path
    locales = Path(__file__).resolve().parents[1] / "app" / "locales"
    required = {
        "home.filters", "home.search", "home.country", "home.all_countries",
        "home.filter", "home.page", "home.previous", "home.next", "home.pagination", "species.dog", "species.cat",
    }
    dictionaries = [json.loads((locales / f"{code}.json").read_text(encoding="utf-8"))
                   for code in ("en", "pt", "es", "fr", "de")]
    assert all(required <= set(dictionary) for dictionary in dictionaries)
    assert all(set(dictionaries[0]) <= set(dictionary) for dictionary in dictionaries[1:])
