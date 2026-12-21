import time

from sqlmodel import Session, SQLModel, create_engine
from sqlalchemy.pool import StaticPool
from starlette.testclient import TestClient

from app import database
from app.main import app
from app.models import Animal, Organization, Story


def test_home_and_search_with_1000_stories_are_fast_and_paginate_by_12():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    SQLModel.metadata.create_all(engine)
    with Session(engine) as session:
        org = Organization(slug="load-org", name="Load Fictional Org", city="Test City", country="Testland",
                           email="load@example.invalid", password_hash="x", status="approved")
        session.add(org)
        session.commit()
        session.refresh(org)
        for i in range(1000):
            animal = Animal(organization_id=org.id, slug=f"load-animal-{i}", name=f"LoadAnimal{i}", species="Dog",
                            photo_path="/static/images/mel.svg")
            session.add(animal)
            session.flush()
            session.add(Story(organization_id=org.id, animal_id=animal.id, slug=f"load-story-{i}", title=f"Story {i}",
                              body="Fictional test story.", published=True))
        session.commit()

    def override_session():
        with Session(engine) as session:
            yield session
    app.dependency_overrides[database.get_session] = override_session
    try:
        with TestClient(app) as client:
            for url in ("/", "/?page=2", "/?page=84", "/?q=LoadAnimal999", "/?country=Testland&page=3"):
                started = time.perf_counter()
                response = client.get(url)
                elapsed = time.perf_counter() - started
                assert response.status_code == 200 and elapsed < 2, (url, elapsed)
            assert client.get("/").text.count('class="story-card"') == 12
            assert client.get("/?page=83").text.count('class="story-card"') == 12
            assert client.get("/?page=84").text.count('class="story-card"') == 1000 - 83 * 12
            assert client.get("/?page=85").text.count('class="story-card"') == 0
            assert client.get("/?q=LoadAnimal999").text.count('class="story-card"') == 1
    finally:
        app.dependency_overrides.clear()
        engine.dispose()
