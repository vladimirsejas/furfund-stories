"""Baseline schema for existing installations.

Revision ID: 0001_baseline
Revises:
"""
from alembic import op
import sqlalchemy as sa

revision = "0001_baseline"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Create only the original tables. Existing installations can be stamped
    # at this baseline before upgrading; create_table is guarded by inspection
    # to preserve records and support databases that already have these tables.
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    existing = set(inspector.get_table_names())

    if "organization" not in existing:
        op.create_table(
            "organization",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("slug", sa.String(length=80), nullable=False),
            sa.Column("name", sa.String(length=160), nullable=False),
            sa.Column("description", sa.String(length=2000), nullable=False),
            sa.Column("city", sa.String(length=120), nullable=False),
            sa.Column("country", sa.String(length=120), nullable=False),
            sa.Column("email", sa.String(length=254), nullable=False),
            sa.Column("password_hash", sa.String(), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        )
    if "animal" not in existing:
        op.create_table(
            "animal",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("organization_id", sa.Integer(), sa.ForeignKey("organization.id"), nullable=False),
            sa.Column("slug", sa.String(length=100), nullable=False),
            sa.Column("name", sa.String(length=100), nullable=False),
            sa.Column("species", sa.String(length=40), nullable=False),
            sa.Column("photo_path", sa.String(length=500), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        )
    if "story" not in existing:
        op.create_table(
            "story",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("organization_id", sa.Integer(), sa.ForeignKey("organization.id"), nullable=False),
            sa.Column("animal_id", sa.Integer(), sa.ForeignKey("animal.id"), nullable=False),
            sa.Column("slug", sa.String(length=120), nullable=False),
            sa.Column("title", sa.String(length=180), nullable=False),
            sa.Column("body", sa.String(length=10000), nullable=False),
            sa.Column("published", sa.Boolean(), nullable=False),
            sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        )

    inspector = sa.inspect(bind)
    indexes = {
        table: {item["name"] for item in inspector.get_indexes(table)}
        for table in ("organization", "animal", "story")
    }
    for table, name, columns, unique in [
        ("organization", "ix_organization_slug", ["slug"], True),
        ("organization", "ix_organization_email", ["email"], True),
        ("animal", "ix_animal_organization_id", ["organization_id"], False),
        ("animal", "ix_animal_slug", ["slug"], True),
        ("story", "ix_story_organization_id", ["organization_id"], False),
        ("story", "ix_story_animal_id", ["animal_id"], True),
        ("story", "ix_story_slug", ["slug"], True),
        ("story", "ix_story_published", ["published"], False),
    ]:
        if name not in indexes[table]:
            op.create_index(name, table, columns, unique=unique)


def downgrade() -> None:
    # The baseline represents pre-existing application data. Automatically
    # dropping its tables would destroy user records, so downgrade is blocked.
    raise RuntimeError("Baseline downgrade is intentionally disabled to protect existing FurFund data.")
