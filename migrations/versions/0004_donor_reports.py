"""Create append-only donor reports.
Revision ID: 0004_donor_reports
Revises: 0003_organization_approval
"""
from alembic import op
import sqlalchemy as sa
revision = "0004_donor_reports"
down_revision = "0003_organization_approval"
branch_labels = None
depends_on = None

def upgrade() -> None:
    op.create_table("donor_report", sa.Column("id", sa.Integer(), primary_key=True), sa.Column("organization_id", sa.Integer(), sa.ForeignKey("organization.id"), nullable=False), sa.Column("story_id", sa.Integer(), sa.ForeignKey("story.id"), nullable=False), sa.Column("reason", sa.String(30), nullable=False), sa.Column("note", sa.String(500), nullable=False, server_default=""), sa.Column("client_hash", sa.String(64), nullable=False), sa.Column("created_at", sa.DateTime(timezone=True), nullable=False))
    for column in ("organization_id", "story_id", "reason", "client_hash", "created_at"):
        op.create_index(f"ix_donor_report_{column}", "donor_report", [column])

def downgrade() -> None:
    raise RuntimeError("Donor reports are append-only and require an explicit archival decision before rollback.")
