"""Alembic environment: the database address comes from settings.

Адрес базы — настройка приложения, как все прочие (NFR ЛР 2А, фактор III
из ЛР 3А): в alembic.ini строки sqlalchemy.url нет. Тесты передают адрес
явно через set_main_option — тогда он имеет приоритет.
"""

import asyncio
from logging.config import fileConfig

from alembic import context
from sqlalchemy import pool
from sqlalchemy.engine import Connection
from sqlalchemy.ext.asyncio import async_engine_from_config

from evenings.config import get_settings

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# Миграции пишутся на SQL руками; отображения нет, target_metadata не нужен.
target_metadata = None


def _connection_url() -> str:
    """Explicit main option wins (tests); otherwise the address comes from settings."""
    explicit = config.get_main_option("sqlalchemy.url")
    if explicit:
        return explicit
    dsn = str(get_settings().database_url)
    # Драйвер асинхронный; SQLAlchemy для asyncpg требует суффикс dialect.
    if dsn.startswith("postgresql://"):
        dsn = "postgresql+asyncpg://" + dsn.removeprefix("postgresql://")
    return dsn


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
        url=_connection_url(),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )

    with context.begin_transaction():
        context.run_migrations()


def do_run_migrations(connection: Connection) -> None:
    context.configure(connection=connection, target_metadata=target_metadata)

    with context.begin_transaction():
        context.run_migrations()


async def run_async_migrations() -> None:
    """Create an Engine and associate a connection with the context."""
    connectable = async_engine_from_config(
        {"sqlalchemy.url": _connection_url()},
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    async with connectable.connect() as connection:
        await connection.run_sync(do_run_migrations)

    await connectable.dispose()


def run_migrations_online() -> None:
    """Run migrations in 'online' mode."""
    asyncio.run(run_async_migrations())


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
