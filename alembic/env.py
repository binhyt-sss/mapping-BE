from __future__ import annotations

import sys
from logging.config import fileConfig
from pathlib import Path

import sqlalchemy as sa
from alembic import context
from sqlalchemy import engine_from_config, pool

PROJECT_ROOT = Path(__file__).resolve().parents[1]

from src.utils import settings  # noqa: E402
from src.models.database import Base  # noqa: E402
import src.models.alert_rule  # noqa: F401,E402
import src.models.camera  # noqa: F401,E402
import src.models.work_station  # noqa: F401,E402
import src.models.working_zone  # noqa: F401,E402
import src.models.working_zone_access_token  # noqa: F401,E402
import src.models.jobcard_mapping  # noqa: F401,E402

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

config.set_main_option("sqlalchemy.url", settings.database_url)

target_metadata = Base.metadata
DEFAULT_SCHEMA = "public"


def include_object(object_, name, type_, reflected, compare_to):
    if type_ == "table":
        schema = getattr(object_, "schema", DEFAULT_SCHEMA)
        if schema not in (DEFAULT_SCHEMA, None):
            return False
    return True


def run_migrations_offline() -> None:
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        include_schemas=True,
        include_object=include_object,
        version_table_schema=DEFAULT_SCHEMA,
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
        future=True,
    )

    with connectable.connect() as connection:
        if DEFAULT_SCHEMA:
            connection.execute(sa.text(f'CREATE SCHEMA IF NOT EXISTS "{DEFAULT_SCHEMA}"'))

        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            include_schemas=True,
            include_object=include_object,
            version_table_schema=DEFAULT_SCHEMA,
        )

        with context.begin_transaction():
            context.run_migrations()

        # Explicitly commit if a transaction is still open.
        # SQLAlchemy 2.0 starts an implicit transaction on first execute,
        # which may remain active after Alembic finishes unless we commit it.
        if connection.in_transaction():
            connection.commit()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
