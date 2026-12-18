from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlmodel import SQLModel, Session, create_engine, select

from app.models import Organization, Animal, Story


ROOT = Path(__file__).resolve().parents[1]


def migration_config(database_url: str) -> Config:
    config = Config(str(ROOT / "alembic.ini"))
    config.set_main_option("sqlalchemy.url", database_url.replace("%", "%%"))
    return config


def test_fresh_database_upgrades_to_head(tmp_path, monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    database = tmp_path / "fresh.db"
    config = migration_config(f"sqlite:///{database}")
    command.upgrade(config, "head")
    # Reapplying the same target must be a no-op.
    command.upgrade(config, "head")

    engine = create_engine(f"sqlite:///{database}")
    try:
        tables = set(SQLModel.metadata.tables)
        with engine.connect() as connection:
            from sqlalchemy import inspect
            actual = set(inspect(connection).get_table_names())
        assert tables.issubset(actual)
        assert "alembic_version" in actual
    finally:
        engine.dispose()


def test_existing_records_survive_migration_to_story_updates(tmp_path, monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    database = tmp_path / "legacy.db"
    url = f"sqlite:///{database}"
    engine = create_engine(url)
    try:
        # Reproduce the pre-Alembic installation: original three tables only.
        SQLModel.metadata.create_all(
            engine,
            tables=[Organization.__table__, Animal.__table__, Story.__table__],
        )
        with Session(engine) as session:
            organization = Organization(
                slug="abrigo-legado", name="Abrigo legado", city="Rio Claro",
                country="Brasil", email="legado@example.org", password_hash="hash-legado",
            )
            session.add(organization)
            session.commit()
            session.refresh(organization)
            animal = Animal(
                organization_id=organization.id, slug="mel-legado",
                name="Mel", species="Cão",
            )
            session.add(animal)
            session.commit()
            session.refresh(animal)
            story = Story(
                organization_id=organization.id, animal_id=animal.id,
                slug="historia-mel-legado", title="História original",
                body="Este texto deve permanecer intacto.",
            )
            session.add(story)
            session.commit()
            story_id = story.id
            organization_id = organization.id
            animal_id = animal.id

        config = migration_config(url)
        # Upgrade an unversioned legacy database directly. The guarded
        # baseline must recognize its tables and preserve all existing rows.
        command.upgrade(config, "head")
        command.upgrade(config, "head")

        with Session(engine) as session:
            preserved = session.get(Story, story_id)
            assert preserved is not None
            assert preserved.title == "História original"
            assert preserved.body == "Este texto deve permanecer intacto."
            assert session.get(Organization, organization_id) is not None
            assert session.get(Animal, animal_id) is not None
            assert session.exec(select(Story).where(Story.id == story_id)).first() is not None
    finally:
        engine.dispose()
