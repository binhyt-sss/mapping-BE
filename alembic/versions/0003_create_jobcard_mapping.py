"""create jobcard_mapping table

Revision ID: 0003_create_jobcard_mapping
Revises: 0002_add_zone_type
Create Date: 2025-12-22

"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision = "0003_create_jobcard_mapping"
down_revision = "0002_add_zone_type"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Create jobcard_mapping table."""
    op.create_table(
        "jobcard_mapping",
        sa.Column("jobcard_id", sa.String(length=50), primary_key=True),
        sa.Column("user_erp_id", sa.String(length=255), nullable=True),
        sa.Column(
            "erp_work_station_id",
            sa.String(length=50),
            sa.ForeignKey("public.work_station.erp_work_station_id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("start_time", sa.DateTime(timezone=True), nullable=True),
        sa.Column("end_time", sa.DateTime(timezone=True), nullable=True),
        schema="public",
    )


def downgrade() -> None:
    """Drop jobcard_mapping table."""
    op.drop_table("jobcard_mapping", schema="public")
