"""Optional animal facts and a separate table for adoption estimates.

Revision ID: 0012_adoption_estimate
Revises: 0011_organization_proof
"""
from alembic import op
import sqlalchemy as sa

revision = "0012_adoption_estimate"
down_revision = "0011_organization_proof"
branch_labels = None
depends_on = None

FACTS = ("age_months", "sex", "size", "fur_length", "vaccinated", "dewormed", "sterilized", "health")


def upgrade() -> None:
    for name in FACTS:
        op.add_column("animal", sa.Column(name, sa.Integer(), nullable=True))
    op.add_column("animal", sa.Column("mixed_breed", sa.Boolean(), nullable=True))
    op.add_column("animal", sa.Column("description", sa.String(1000), nullable=False, server_default=""))
    op.create_table(
        "adoption_estimate",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("animal_id", sa.Integer(), sa.ForeignKey("animal.id"), nullable=False),
        sa.Column("model_version", sa.String(80), nullable=False),
        sa.Column("score", sa.Float(), nullable=False),
        sa.Column("inputs", sa.String(1000), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_index("ix_adoption_estimate_animal_id", "adoption_estimate", ["animal_id"])


def downgrade() -> None:
    op.drop_index("ix_adoption_estimate_animal_id", table_name="adoption_estimate")
    op.drop_table("adoption_estimate")
    with op.batch_alter_table("animal") as batch:
        for name in ("description", "mixed_breed", *reversed(FACTS)):
            batch.drop_column(name)
