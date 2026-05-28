"""create core tables"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision = "0001_create_core_tables"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "alert_rule",
        sa.Column("alert_rule_id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("rule_name", sa.String(length=255), nullable=True),
        sa.Column("rule_type", sa.String(length=50), nullable=False, server_default=sa.text("'default'")),
        sa.Column("noise_filter_sec", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("threshold_seconds", sa.Integer(), nullable=True),
        schema="public",
    )

    op.create_table(
        "camera",
        sa.Column("camera_id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("camera_name", sa.String(length=255), nullable=True),
        sa.Column("camera_url", sa.String(length=255), nullable=True),
        sa.Column("frame_width", sa.Integer(), nullable=False, server_default=sa.text("1920")),
        sa.Column("frame_height", sa.Integer(), nullable=False, server_default=sa.text("1080")),
        schema="public",
    )

    op.create_table(
        "working_zone",
        sa.Column("zone_id", sa.String(length=50), primary_key=True),
        sa.Column("zone_name", sa.String(length=255), nullable=True),
        sa.Column("camera_id", sa.Integer(), sa.ForeignKey("public.camera.camera_id"), nullable=False),
        sa.Column("x1", sa.SmallInteger(), nullable=False, server_default=sa.text("0")),
        sa.Column("y1", sa.SmallInteger(), nullable=False, server_default=sa.text("0")),
        sa.Column("x2", sa.SmallInteger(), nullable=False, server_default=sa.text("0")),
        sa.Column("y2", sa.SmallInteger(), nullable=False, server_default=sa.text("0")),
        sa.Column("x3", sa.SmallInteger(), nullable=False, server_default=sa.text("0")),
        sa.Column("y3", sa.SmallInteger(), nullable=False, server_default=sa.text("0")),
        sa.Column("x4", sa.SmallInteger(), nullable=False, server_default=sa.text("0")),
        sa.Column("y4", sa.SmallInteger(), nullable=False, server_default=sa.text("0")),
        sa.Column("alert_rule_id", sa.Integer(), sa.ForeignKey("public.alert_rule.alert_rule_id"), nullable=True),
        schema="public",
    )

    op.create_table(
        "work_station",
        sa.Column("erp_work_station_id", sa.String(length=50), primary_key=True),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column(
            "zone_id",
            sa.String(length=50),
            sa.ForeignKey("public.working_zone.zone_id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "camera_id",
            sa.Integer(),
            sa.ForeignKey("public.camera.camera_id", ondelete="CASCADE"),
            nullable=False,
        ),
        schema="public",
    )

    op.create_table(
        "zone_access_token",
        sa.Column(
            "zone_id",
            sa.String(length=50),
            sa.ForeignKey("public.working_zone.zone_id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("tb_access_token", sa.String(length=255), nullable=False),
        sa.Column("tb_device_id", sa.String(length=255), nullable=True),
        schema="public",
    )


def downgrade() -> None:
    op.drop_table("zone_access_token", schema="public")
    op.drop_table("work_station", schema="public")
    op.drop_table("working_zone", schema="public")
    op.drop_table("camera", schema="public")
    op.drop_table("alert_rule", schema="public")
