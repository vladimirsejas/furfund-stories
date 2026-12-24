"""Photos kept in the database, and the rating protection for PostgreSQL.

Revision ID: 0013_stored_files
Revises: 0012_adoption_estimate
"""
from alembic import op
import sqlalchemy as sa

revision = "0013_stored_files"
down_revision = "0012_adoption_estimate"
branch_labels = None
depends_on = None

POSTGRES_RATING_PROTECTION = (
    """CREATE OR REPLACE FUNCTION furfund_rating_no_delete() RETURNS trigger AS $$
    BEGIN RAISE EXCEPTION 'ratings cannot be deleted'; END; $$ LANGUAGE plpgsql""",
    """CREATE TRIGGER sponsorship_rating_no_delete BEFORE DELETE ON sponsorship_rating
    FOR EACH ROW EXECUTE FUNCTION furfund_rating_no_delete()""",
    """CREATE OR REPLACE FUNCTION furfund_rating_no_star_change() RETURNS trigger AS $$
    BEGIN RAISE EXCEPTION 'stars and sponsorship of a rating cannot be changed'; END; $$ LANGUAGE plpgsql""",
    """CREATE TRIGGER sponsorship_rating_no_star_change BEFORE UPDATE OF stars, sponsorship_id ON sponsorship_rating
    FOR EACH ROW EXECUTE FUNCTION furfund_rating_no_star_change()""",
)


def upgrade() -> None:
    op.create_table(
        "stored_file",
        sa.Column("name", sa.String(120), primary_key=True),
        sa.Column("content", sa.LargeBinary(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    if op.get_bind().dialect.name == "postgresql":
        # SQLite gets its triggers from migration 0007; PostgreSQL needs the same rule written for it.
        for statement in POSTGRES_RATING_PROTECTION:
            op.execute(statement)


def downgrade() -> None:
    if op.get_bind().dialect.name == "postgresql":
        op.execute("DROP TRIGGER IF EXISTS sponsorship_rating_no_star_change ON sponsorship_rating")
        op.execute("DROP TRIGGER IF EXISTS sponsorship_rating_no_delete ON sponsorship_rating")
        op.execute("DROP FUNCTION IF EXISTS furfund_rating_no_star_change()")
        op.execute("DROP FUNCTION IF EXISTS furfund_rating_no_delete()")
    op.drop_table("stored_file")
