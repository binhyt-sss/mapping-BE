"""add user_erp_id column to jobcard_mapping

Revision ID: 0005_add_user_erp_id_column
Revises: 0004_ws_zone_junction
Create Date: 2025-12-22

"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision = "0005_add_user_erp_id_column"
down_revision = "0004_ws_zone_junction"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Add user_erp_id column if it is missing (backfill for older DBs)."""
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    columns = {col["name"] for col in inspector.get_columns("jobcard_mapping", schema="public")}

    if "user_erp_id" not in columns:
        op.add_column(
            "jobcard_mapping",
            sa.Column("user_erp_id", sa.String(length=255), nullable=True),
            schema="public",
        )


def downgrade() -> None:
    """Remove user_erp_id column if it exists."""
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    columns = {col["name"] for col in inspector.get_columns("jobcard_mapping", schema="public")}

    if "user_erp_id" in columns:
        op.drop_column("jobcard_mapping", "user_erp_id", schema="public")
