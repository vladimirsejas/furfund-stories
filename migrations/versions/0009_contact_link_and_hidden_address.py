"""Contact is a link; the visit address is hidden unless the organization chooses to show it. No phone field.

Revision ID: 0009_contact_link
Revises: 0008_public_contact
"""
from alembic import op
import sqlalchemy as sa

revision = "0009_contact_link"
down_revision = "0008_public_contact"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("organization", sa.Column("contact_address_public", sa.Boolean(), nullable=False, server_default=sa.false()))
    # Addresses entered earlier were never confirmed as public by their owners: they stay hidden (flag false).
    with op.batch_alter_table("organization") as batch:
        batch.drop_column("contact_phone")


def downgrade() -> None:
    raise RuntimeError("Contact details are organization data; roll back only from a backup.")
