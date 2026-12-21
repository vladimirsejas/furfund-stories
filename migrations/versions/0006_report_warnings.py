"""Reports become public warnings instead of hiding an organization.

Revision ID: 0006_report_warnings
Revises: 0005_sponsorship_reviews
"""
from alembic import op
import sqlalchemy as sa

revision = "0006_report_warnings"
down_revision = "0005_sponsorship_reviews"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("donor_report") as batch:
        batch.add_column(sa.Column("archived_at", sa.DateTime(timezone=True), nullable=True))
    # Organizations that an earlier version put "under review" are shown again; the warning is derived from their reports.
    op.execute("UPDATE organization SET status = 'approved' WHERE status = 'under_review'")


def downgrade() -> None:
    raise RuntimeError("Report archival history must not be dropped automatically.")
