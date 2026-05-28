"""create work_station_zone junction table

Revision ID: 0004_ws_zone_junction
Revises: 0003_create_jobcard_mapping
Create Date: 2025-12-22

"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision = "0004_ws_zone_junction"
down_revision = "0003_create_jobcard_mapping"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """
    Create work_station_zone junction table and migrate data.

    Steps:
    1. Create work_station_zone junction table
    2. Migrate existing zone_id data from work_station to junction table
    3. Drop zone_id column from work_station
    """
    # Step 1: Create junction table
    op.create_table(
        "work_station_zone",
        sa.Column(
            "erp_work_station_id",
            sa.String(length=50),
            sa.ForeignKey("public.work_station.erp_work_station_id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column(
            "zone_id",
            sa.String(length=50),
            sa.ForeignKey("public.working_zone.zone_id", ondelete="CASCADE"),
            primary_key=True,
        ),
        schema="public",
    )

    # Step 2: Migrate existing data
    # Copy data from work_station.zone_id to work_station_zone junction table
    op.execute("""
        INSERT INTO public.work_station_zone (erp_work_station_id, zone_id)
        SELECT erp_work_station_id, zone_id
        FROM public.work_station
        WHERE zone_id IS NOT NULL
    """)

    # Step 3: Drop zone_id column from work_station
    op.drop_constraint(
        "work_station_zone_id_fkey",
        "work_station",
        schema="public",
        type_="foreignkey"
    )
    op.drop_column("work_station", "zone_id", schema="public")


def downgrade() -> None:
    """
    Reverse the migration.

    Steps:
    1. Add zone_id column back to work_station
    2. Migrate one zone per work_station back (if multiple zones exist, pick first one)
    3. Drop work_station_zone junction table
    """
    # Step 1: Add zone_id column back
    op.add_column(
        "work_station",
        sa.Column("zone_id", sa.String(length=50), nullable=True),
        schema="public",
    )

    # Step 2: Migrate data back (pick first zone for each work_station)
    op.execute("""
        UPDATE public.work_station ws
        SET zone_id = (
            SELECT zone_id
            FROM public.work_station_zone wsz
            WHERE wsz.erp_work_station_id = ws.erp_work_station_id
            LIMIT 1
        )
    """)

    # Step 3: Make zone_id NOT NULL and add FK constraint
    op.alter_column(
        "work_station",
        "zone_id",
        nullable=False,
        schema="public",
    )
    op.create_foreign_key(
        "work_station_zone_id_fkey",
        "work_station",
        "working_zone",
        ["zone_id"],
        ["zone_id"],
        source_schema="public",
        referent_schema="public",
        ondelete="CASCADE",
    )

    # Step 4: Drop junction table
    op.drop_table("work_station_zone", schema="public")
