"""Add organization registration, approval status and append-only audit events.

Revision ID: 0003_organization_approval
Revises: 0002_story_updates
"""
from alembic import op
import sqlalchemy as sa

revision = "0003_organization_approval"
down_revision = "0002_story_updates"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("organization") as batch:
        batch.add_column(sa.Column("legal_name", sa.String(length=160), nullable=False, server_default=""))
        batch.add_column(sa.Column("country_code", sa.String(length=2), nullable=False, server_default="XX"))
        batch.add_column(sa.Column("registration_number", sa.String(length=64), nullable=False, server_default=""))
        batch.add_column(sa.Column("registry_name", sa.String(length=160), nullable=False, server_default=""))
        batch.add_column(sa.Column("registry_url", sa.String(length=300), nullable=False, server_default=""))
        batch.add_column(sa.Column("bank_display_name", sa.String(length=160), nullable=False, server_default=""))
        batch.add_column(sa.Column("payment_info", sa.String(length=1000), nullable=False, server_default=""))
        batch.add_column(sa.Column("status", sa.String(length=20), nullable=False, server_default="approved"))
        batch.add_column(sa.Column("verification_level", sa.String(length=20), nullable=False, server_default="informed"))
        batch.add_column(sa.Column("checked_at", sa.DateTime(timezone=True), nullable=True))
    op.create_index("ix_organization_status", "organization", ["status"])
    op.create_table(
        "audit_event",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("organization_id", sa.Integer(), sa.ForeignKey("organization.id"), nullable=False),
        sa.Column("actor_email", sa.String(length=254), nullable=False, server_default=""),
        sa.Column("action", sa.String(length=40), nullable=False),
        sa.Column("detail", sa.String(length=2000), nullable=False, server_default=""),
    )
    op.create_index("ix_audit_event_created_at", "audit_event", ["created_at"])
    op.create_index("ix_audit_event_organization_id", "audit_event", ["organization_id"])


def downgrade() -> None:
    raise RuntimeError("Approval and audit history require an explicit archival decision before rollback.")
