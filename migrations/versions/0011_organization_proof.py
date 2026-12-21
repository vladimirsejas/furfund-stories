"""Credibility area: positive proofs (links only) informed by each entity.

Revision ID: 0011_organization_proof
Revises: 0010_registration_kind
"""
from alembic import op
import sqlalchemy as sa

revision = "0011_organization_proof"
down_revision = "0010_registration_kind"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "organization_proof",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("organization_id", sa.Integer(), sa.ForeignKey("organization.id"), nullable=False),
        sa.Column("kind", sa.String(40), nullable=False),
        sa.Column("label", sa.String(80), nullable=False),
        sa.Column("url", sa.String(300), nullable=False),
        sa.Column("note", sa.String(200), nullable=False, server_default=""),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_index("ix_organization_proof_organization_id", "organization_proof", ["organization_id"])


def downgrade() -> None:
    op.drop_index("ix_organization_proof_organization_id", table_name="organization_proof")
    op.drop_table("organization_proof")
