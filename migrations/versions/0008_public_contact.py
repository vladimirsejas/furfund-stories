"""Optional public contact details of an organization.

Revision ID: 0008_public_contact
Revises: 0007_ratings_protection
"""
from alembic import op
import sqlalchemy as sa

revision = "0008_public_contact"
down_revision = "0007_ratings_protection"
branch_labels = None
depends_on = None


def upgrade() -> None:
    for name, size in (("contact_website", 200), ("contact_phone", 40), ("contact_address", 300)):
        op.add_column("organization", sa.Column(name, sa.String(size), nullable=False, server_default=""))


def downgrade() -> None:
    raise RuntimeError("Contact details are organization data; roll back only from a backup.")
