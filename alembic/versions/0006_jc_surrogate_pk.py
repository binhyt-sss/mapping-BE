"""add surrogate primary key to jobcard_mapping

Revision ID: 0006_jc_surrogate_pk
Revises: 0005_add_user_erp_id_column
Create Date: 2025-12-23

"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision = "0006_jc_surrogate_pk"
down_revision = "0005_add_user_erp_id_column"
branch_labels = None
depends_on = None


def _get_columns(inspector):
    return {col["name"] for col in inspector.get_columns("jobcard_mapping", schema="public")}


def upgrade() -> None:
    """Add surrogate PK (id) and index jobcard_id."""
    bind = op.get_bind()
    inspector = sa.inspect(bind)

    columns = _get_columns(inspector)

    if "id" not in columns:
        # Create sequence before referencing column
        op.execute(sa.text("CREATE SEQUENCE IF NOT EXISTS public.jobcard_mapping_id_seq"))

        # Add nullable column with default to backfill existing rows
        op.add_column(
            "jobcard_mapping",
            sa.Column(
                "id",
                sa.Integer(),
                server_default=sa.text("nextval('public.jobcard_mapping_id_seq')"),
                nullable=True,
            ),
            schema="public",
        )

        # Populate existing rows
        op.execute(
            sa.text(
                "UPDATE public.jobcard_mapping "
                "SET id = nextval('public.jobcard_mapping_id_seq') "
                "WHERE id IS NULL"
            )
        )

        # Make column non-nullable for new data
        op.alter_column(
            "jobcard_mapping",
            "id",
            nullable=False,
            server_default=sa.text("nextval('public.jobcard_mapping_id_seq')"),
            schema="public",
        )

        # Own the sequence by the new column
        op.execute(
            sa.text(
                "ALTER SEQUENCE public.jobcard_mapping_id_seq "
                "OWNED BY public.jobcard_mapping.id"
            )
        )

    # Drop old PK on jobcard_id if present
    pk = inspector.get_pk_constraint("jobcard_mapping", schema="public")
    pk_cols = pk.get("constrained_columns") or []
    pk_name = pk.get("name")
    if pk_cols == ["jobcard_id"] and pk_name:
        op.drop_constraint(pk_name, "jobcard_mapping", type_="primary", schema="public")

    # Ensure new PK on id
    pk = sa.inspect(bind).get_pk_constraint("jobcard_mapping", schema="public")
    pk_cols = pk.get("constrained_columns") or []
    if "id" not in pk_cols:
        op.create_primary_key(
            "jobcard_mapping_id_pkey",
            "jobcard_mapping",
            ["id"],
            schema="public",
        )

    # Add index for jobcard_id lookups
    indexes = {ix["name"] for ix in inspector.get_indexes("jobcard_mapping", schema="public")}
    if "ix_jobcard_mapping_jobcard_id" not in indexes:
        op.create_index(
            "ix_jobcard_mapping_jobcard_id",
            "jobcard_mapping",
            ["jobcard_id"],
            unique=False,
            schema="public",
        )


def downgrade() -> None:
    """Revert surrogate PK change (may fail if duplicate jobcard_id rows exist)."""
    bind = op.get_bind()
    inspector = sa.inspect(bind)

    # Drop index if present
    indexes = {ix["name"] for ix in inspector.get_indexes("jobcard_mapping", schema="public")}
    if "ix_jobcard_mapping_jobcard_id" in indexes:
        op.drop_index("ix_jobcard_mapping_jobcard_id", table_name="jobcard_mapping", schema="public")

    # Drop PK on id if present
    pk = inspector.get_pk_constraint("jobcard_mapping", schema="public")
    pk_cols = pk.get("constrained_columns") or []
    pk_name = pk.get("name")
    if "id" in pk_cols and pk_name:
        op.drop_constraint(pk_name, "jobcard_mapping", type_="primary", schema="public")

    # Remove id column and sequence
    columns = _get_columns(sa.inspect(bind))
    if "id" in columns:
        op.drop_column("jobcard_mapping", "id", schema="public")
        op.execute(sa.text("DROP SEQUENCE IF EXISTS public.jobcard_mapping_id_seq"))

    # Restore PK on jobcard_id
    pk = sa.inspect(bind).get_pk_constraint("jobcard_mapping", schema="public")
    pk_cols = pk.get("constrained_columns") or []
    if pk_cols != ["jobcard_id"]:
        op.create_primary_key(
            "jobcard_mapping_pkey",
            "jobcard_mapping",
            ["jobcard_id"],
            schema="public",
        )
