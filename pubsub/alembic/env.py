import asyncio
from logging.config import fileConfig

from sqlalchemy.ext.asyncio import create_async_engine

import models  # noqa: F401 — registers ORM classes with Base.metadata
from alembic import context
from config import settings
from database import Base

# Alembic Config object — gives access to values in alembic.ini
config = context.config

# Inject the runtime DATABASE_URL so we never hard-code credentials
_URL_KEY = "sqlalchemy.url"
config.set_main_option(_URL_KEY, settings.DATABASE_URL)

# Set up Python logging from alembic.ini
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def run_migrations_offline() -> None:
    """Run migrations without a live DB connection (outputs SQL to stdout)."""
    url = settings.DATABASE_URL
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


def do_run_migrations(connection):  # type: ignore[no-untyped-def]
    context.configure(connection=connection, target_metadata=target_metadata)
    with context.begin_transaction():
        context.run_migrations()


async def run_migrations_online() -> None:
    """Run migrations against a live async DB connection."""
    url = settings.DATABASE_URL
    connectable = create_async_engine(url)

    async with connectable.connect() as connection:
        await connection.run_sync(do_run_migrations)

    await connectable.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    asyncio.run(run_migrations_online())
