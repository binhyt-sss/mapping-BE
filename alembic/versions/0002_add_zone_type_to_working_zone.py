"""add zone_type to working_zone

Revision ID: 0002_add_zone_type
Revises: 0001_create_core_tables
Create Date: 2025-12-22

"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision = "0002_add_zone_type"
down_revision = "0001_create_core_tables"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Add zone_type column to working_zone table."""
    op.add_column(
        "working_zone",
        sa.Column("zone_type", sa.String(length=50), nullable=True),
        schema="public",
    )


def downgrade() -> None:
    """Remove zone_type column from working_zone table."""
    op.drop_column("working_zone", "zone_type", schema="public")
