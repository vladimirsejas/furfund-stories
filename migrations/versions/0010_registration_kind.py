"""Two trust levels: organization with a registration, or independent protector without one.

Revision ID: 0010_registration_kind
Revises: 0009_contact_link
"""
from alembic import op
import sqlalchemy as sa

revision = "0010_registration_kind"
down_revision = "0009_contact_link"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("organization", sa.Column("registration_kind", sa.String(12), nullable=False, server_default="registered"))
    op.add_column("organization", sa.Column("reference_url", sa.String(300), nullable=False, server_default=""))
    op.add_column("organization", sa.Column("reference_note", sa.String(500), nullable=False, server_default=""))


def downgrade() -> None:
    with op.batch_alter_table("organization") as batch:
        batch.drop_column("reference_note")
        batch.drop_column("reference_url")
        batch.drop_column("registration_kind")
