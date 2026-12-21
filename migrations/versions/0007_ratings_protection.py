"""Ratings become permanent; comments can be hidden; new help types.

Revision ID: 0007_ratings_protection
Revises: 0006_report_warnings
"""
from alembic import op
import sqlalchemy as sa

revision = "0007_ratings_protection"
down_revision = "0006_report_warnings"
branch_labels = None
depends_on = None

TRIGGERS = (
    "CREATE TRIGGER IF NOT EXISTS sponsorship_rating_no_delete BEFORE DELETE ON sponsorship_rating "
    "BEGIN SELECT RAISE(ABORT, 'ratings cannot be deleted'); END",
    "CREATE TRIGGER IF NOT EXISTS sponsorship_rating_no_star_change BEFORE UPDATE OF stars, sponsorship_id ON sponsorship_rating "
    "BEGIN SELECT RAISE(ABORT, 'stars and sponsorship of a rating cannot be changed'); END",
)


def upgrade() -> None:
    op.add_column("sponsorship_rating", sa.Column("comment_visibility", sa.String(20), nullable=False, server_default="visible"))
    # Offers recorded with the former help types keep their value; the pages show them as "earlier type of help".
    if op.get_bind().dialect.name == "sqlite":
        for statement in TRIGGERS:
            op.execute(statement)


def downgrade() -> None:
    raise RuntimeError("Ratings are permanent; roll back only from a backup.")
