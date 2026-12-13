from __future__ import annotations

import os
import sys
from logging.config import fileConfig
from pathlib import Path

from alembic import context
from alembic.script import ScriptDirectory
from sqlalchemy import engine_from_config, inspect, pool, text

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.database import Base  # noqa: E402
import app.models  # noqa: E402,F401
from migrations.schema_guard import (  # noqa: E402
    validate_baseline_shape,
    validate_recorded_revision_shape,
)

config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

database_url = os.getenv("DATABASE_URL")
if database_url:
    config.set_main_option("sqlalchemy.url", database_url.replace("%", "%%"))

target_metadata = Base.metadata


def _validate_migration_lineage(connection) -> None:
    """Refuse unknown, empty, or divergent Alembic histories before any DDL."""
    inspector = inspect(connection)
    if "alembic_version" not in inspector.get_table_names():
        validate_baseline_shape(connection, require_all_tables=False)
        return

    revisions = connection.execute(text("SELECT version_num FROM alembic_version")).scalars().all()
    if len(revisions) != 1:
        raise RuntimeError(
            "The database has an empty or branched Alembic history. No migration was run; "
            "reconcile its migration records using the original migration files."
        )

    known_revisions = {script.revision for script in ScriptDirectory.from_config(config).walk_revisions()}
    unknown = sorted(set(revisions) - known_revisions)
    if unknown:
        raise RuntimeError(
            "The database contains an Alembic revision not present in this checkout. "
            "No revision was stamped and no migration was run. Restore its migration history "
            "or create a reviewed bridge revision that preserves the deployed lineage."
        )

    # A recorded revision promises the columns and security defaults introduced
    # by that exact migration, not only the root table names.
    validate_recorded_revision_shape(connection, revisions[0])


def run_migrations_offline() -> None:
    context.configure(
        url=config.get_main_option("sqlalchemy.url"), target_metadata=target_metadata,
        literal_binds=True, dialect_opts={"paramstyle": "named"}, compare_type=True,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.", poolclass=pool.NullPool,
    )
    with connectable.connect() as connection:
        _validate_migration_lineage(connection)
        # SQLAlchemy 2.x may begin an implicit read transaction during inspection.
        # End that read-only transaction before Alembic owns the migration unit.
        if connection.in_transaction():
            connection.rollback()
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            compare_type=True,
            transactional_ddl=True,
        )
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
