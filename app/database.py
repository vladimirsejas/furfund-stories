from sqlalchemy import event
from sqlmodel import SQLModel, Session, create_engine
from sqlalchemy.engine import make_url
from app.config import settings

url = make_url(settings.database_url)
connect_args = {"check_same_thread": False} if url.get_backend_name() == "sqlite" else {}
engine = create_engine(settings.database_url, connect_args=connect_args, pool_pre_ping=True)


def _enable_sqlite_foreign_keys(dbapi_connection, _connection_record) -> None:
    cursor = dbapi_connection.cursor()
    try:
        cursor.execute("PRAGMA foreign_keys=ON")
    finally:
        cursor.close()


if url.get_backend_name() == "sqlite":
    event.listen(engine, "connect", _enable_sqlite_foreign_keys)


def init_db() -> None:
    """Database schema is managed explicitly through Alembic migrations."""
    from app import models  # noqa: F401


def get_session():
    with Session(engine) as session:
        yield session
