from alembic import context
from sqlalchemy import engine_from_config, pool
from sqlmodel import SQLModel

import os
from app import models  # noqa: F401

config = context.config
database_url = os.getenv("DATABASE_URL") or config.get_main_option("sqlalchemy.url")
for _prefix in ("postgres://", "postgresql://"):  # same rule as app/config.py: name the driver
    if database_url.startswith(_prefix):
        database_url = "postgresql+psycopg://" + database_url[len(_prefix):]
config.set_main_option("sqlalchemy.url", database_url.replace("%", "%%"))
target_metadata = SQLModel.metadata


def run_migrations_offline() -> None:
    context.configure(
        url=config.get_main_option("sqlalchemy.url"),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )
    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            compare_type=True,
        )
        with context.begin_transaction():
            context.run_migrations()
    connectable.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
