"""Session version: logout and password changes invalidate cookies already issued.

Revision ID: 0014_session_version
Revises: 0013_stored_files
"""
from alembic import op
import sqlalchemy as sa

revision = "0014_session_version"
down_revision = "0013_stored_files"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # One new column with a default: existing rows get 0 and the previous version of the app keeps working.
    op.add_column("organization", sa.Column("session_version", sa.Integer(), nullable=False, server_default="0"))


def downgrade() -> None:
    with op.batch_alter_table("organization") as batch:
        batch.drop_column("session_version")
