from __future__ import annotations

from datetime import datetime, timezone
from logging.config import fileConfig

from alembic import context
from app.core.config import settings
from app.db.models.base_models import BaseModel
from app.db.utils import import_all_models
from sqlalchemy import create_engine, pool

# Configuración de Alembic
config = context.config

# Logging
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# 📌 IMPORTA TU CONFIG Y MODELOS
import_all_models()

# 👉 Esto le dice a Alembic dónde están los modelos
target_metadata = BaseModel.metadata


# Generate timestamp-based revision IDs like YYYYMMDDHHMMSS with per-second uniqueness
_REV_ID_COUNTS: dict[str, int] = {}


def _next_timestamp_rev_id() -> str:
    base = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
    count = _REV_ID_COUNTS.get(base, 0) + 1
    _REV_ID_COUNTS[base] = count
    return base if count == 1 else f"{base}{count:02d}"


def process_revision_directives(context, revision, directives):
    if not directives:
        return
    script = directives[0]
    if getattr(script, "rev_id", None) is None:
        script.rev_id = _next_timestamp_rev_id()


def run_migrations_offline() -> None:
    """Run migrations in 'offline' mode.

    This configures the context with just a URL
    and not an Engine, though an Engine is acceptable
    here as well.  By skipping the Engine creation
    we don't even need a DBAPI to be available.

    Calls to context.execute() here emit the given string to the
    script output.

    """
    context.configure(
        url=settings.DB_URL,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        process_revision_directives=process_revision_directives,
        # render_item=custom_render_item
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Run migrations in 'online' mode.

    In this scenario we need to create an Engine
    and associate a connection with the context.

    """
    connectable = create_engine(settings.DB_URL, poolclass=pool.NullPool)

    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            process_revision_directives=process_revision_directives,
            # render_item=custom_render_item,
        )

        with context.begin_transaction():
            context.run_migrations()


# Define if the migration should run in offline or online mode
if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
