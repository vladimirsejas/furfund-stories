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
    from sqlalchemy import text

    monkeypatch.delenv("DATABASE_URL", raising=False)
    database = tmp_path / "legacy.db"
    url = f"sqlite:///{database}"
    config = migration_config(url)
    command.upgrade(config, "0001_baseline")

    engine = create_engine(url)
    try:
        with engine.begin() as connection:
            connection.execute(text("""
                INSERT INTO organization
                (id, slug, name, description, city, country, email, password_hash, created_at)
                VALUES (1, 'abrigo-legado', 'Abrigo legado', '', 'Rio Claro', 'Brasil',
                        'legado@example.org', 'hash-legado', '2026-01-01 00:00:00')
            """))
            connection.execute(text("""
                INSERT INTO animal
                (id, organization_id, slug, name, species, photo_path, created_at)
                VALUES (1, 1, 'mel-legado', 'Mel', 'Cão', '/static/images/mel.svg',
                        '2026-01-01 00:00:00')
            """))
            connection.execute(text("""
                INSERT INTO story
                (id, organization_id, animal_id, slug, title, body, published, published_at, created_at)
                VALUES (1, 1, 1, 'historia-mel-legado', 'História original',
                        'Este texto deve permanecer intacto.', 1, NULL, '2026-01-01 00:00:00')
            """))

        command.upgrade(config, "head")
        command.upgrade(config, "head")
        with Session(engine) as session:
            preserved = session.get(Story, 1)
            organization = session.get(Organization, 1)
            assert preserved is not None
            assert preserved.title == "História original"
            assert preserved.body == "Este texto deve permanecer intacto."
            assert organization is not None
            assert organization.status == "approved"
            assert session.get(Animal, 1) is not None
    finally:
        engine.dispose()
