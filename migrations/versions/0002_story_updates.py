"""Add append-only story update history.

Revision ID: 0002_story_updates
Revises: 0001_baseline
"""
from alembic import op
import sqlalchemy as sa

revision = "0002_story_updates"
down_revision = "0001_baseline"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "story_update",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("story_id", sa.Integer(), sa.ForeignKey("story.id"), nullable=False),
        sa.Column("organization_id", sa.Integer(), sa.ForeignKey("organization.id"), nullable=False),
        sa.Column("body", sa.String(length=5000), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_story_update_story_id", "story_update", ["story_id"])
    op.create_index("ix_story_update_organization_id", "story_update", ["organization_id"])
    op.create_index("ix_story_update_created_at", "story_update", ["created_at"])


def downgrade() -> None:
    # Update history may be evidence of care and status changes. Require an
    # explicit archival decision rather than silently dropping those records.
    raise RuntimeError("Story update history is append-only; export and review it before any manual rollback.")
