from sqlmodel import Session, SQLModel, create_engine, select

from app.config import BASE_DIR
from app.demo_showcase import seed_showcase
from app.models import Animal, Organization, Story


def test_showcase_is_added_once_fictional_and_with_existing_photos(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 's.db'}")
    SQLModel.metadata.create_all(engine)
    with Session(engine) as session:
        assert seed_showcase(session) == 4
        assert seed_showcase(session) == 0
        organizations = session.exec(select(Organization)).all()
        assert {o.country_code for o in organizations} == {"CL", "KE"}
        assert all(o.name.startswith("Fictional ") and o.email.endswith("@example.invalid") for o in organizations)
        for animal in session.exec(select(Animal)):
            assert (BASE_DIR / "app" / animal.photo_path.lstrip("/")).is_file()
        stories = session.exec(select(Story)).all()
        assert all(s.published and "fictional example" in s.body for s in stories)
