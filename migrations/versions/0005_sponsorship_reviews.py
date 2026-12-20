"""Create sponsorship commitments, ratings, and one public reply per rating.

Revision ID: 0005_sponsorship_reviews
Revises: 0004_donor_reports
"""
from alembic import op
import sqlalchemy as sa

revision = "0005_sponsorship_reviews"
down_revision = "0004_donor_reports"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "sponsorship",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("organization_id", sa.Integer(), sa.ForeignKey("organization.id"), nullable=False),
        sa.Column("animal_id", sa.Integer(), sa.ForeignKey("animal.id"), nullable=False),
        sa.Column("help_type", sa.String(30), nullable=False),
        sa.Column("public_name", sa.String(40), nullable=False),
        sa.Column("token_hash", sa.String(64), nullable=False),
        sa.Column("requester_hash", sa.String(64), nullable=False),
        sa.Column("status", sa.String(20), nullable=False, server_default="declared"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("confirmed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("withdrawn_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint("token_hash", name="uq_sponsorship_token_hash"),
    )
    for column in ("organization_id", "animal_id", "token_hash", "requester_hash", "status", "created_at"):
        op.create_index(f"ix_sponsorship_{column}", "sponsorship", [column])

    op.create_table(
        "sponsorship_rating",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("sponsorship_id", sa.Integer(), sa.ForeignKey("sponsorship.id"), nullable=False),
        sa.Column("stars", sa.Integer(), nullable=False),
        sa.Column("comment", sa.String(1000), nullable=False, server_default=""),
        sa.Column("is_public", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("withdrawn_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint("sponsorship_id", name="uq_sponsorship_rating_sponsorship_id"),
        sa.CheckConstraint("stars >= 1 AND stars <= 5", name="ck_sponsorship_rating_stars"),
    )
    op.create_index("ix_sponsorship_rating_sponsorship_id", "sponsorship_rating", ["sponsorship_id"])

    op.create_table(
        "sponsorship_reply",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("rating_id", sa.Integer(), sa.ForeignKey("sponsorship_rating.id"), nullable=False),
        sa.Column("organization_id", sa.Integer(), sa.ForeignKey("organization.id"), nullable=False),
        sa.Column("body", sa.String(1000), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("rating_id", name="uq_sponsorship_reply_rating_id"),
    )
    op.create_index("ix_sponsorship_reply_rating_id", "sponsorship_reply", ["rating_id"])
    op.create_index("ix_sponsorship_reply_organization_id", "sponsorship_reply", ["organization_id"])


def downgrade() -> None:
    raise RuntimeError("Sponsorship and review history is retained; archive it explicitly before rollback.")
