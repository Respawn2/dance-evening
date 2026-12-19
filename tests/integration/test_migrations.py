"""Миграции: цикл применения и отката на настоящей базе.

Откат — не дополнительная гипотеза: схема, которую нельзя откатить, держит
вышку в заложниках. Тест гоняет весь цикл вверх и вниз и проверяет,
что каждый откат непуст (у миграции нет права удалять чужие данные молча,
но обязанность вернуть схему — есть).
"""

import asyncio
import os
from pathlib import Path

import asyncpg
import pytest

INTEGRATION_DATABASE_URL = os.environ.get(
    "INTEGRATION_DATABASE_URL", "postgresql://evenings@127.0.0.1:5433/evenings"
)
PROJECT_ROOT = Path(__file__).resolve().parents[2]
REVISIONS = ["head"]  # полный вперёд


@pytest.mark.anyio
async def test_migrations_apply_and_rollback_in_a_cycle() -> None:
    from alembic import command
    from alembic.config import Config

    config = Config(str(PROJECT_ROOT / "alembic.ini"))
    config.set_main_option(
        "sqlalchemy.url", INTEGRATION_DATABASE_URL.replace("postgresql://", "postgresql+asyncpg://")
    )

    # Цикл: вперёд до головы, вниз до основания, снова вперёд.
    # Транзакционный DDL PostgreSQL делает каждый шаг атомарным.
    for _ in range(2):
        await asyncio.to_thread(command.upgrade, config, "head")
        await asyncio.to_thread(command.downgrade, config, "base")
    await asyncio.to_thread(command.upgrade, config, "head")

    conn = await asyncpg.connect(INTEGRATION_DATABASE_URL)
    try:
        version = await conn.fetchval("SELECT version_num FROM alembic_version")
    finally:
        await conn.close()
    assert version is not None


@pytest.mark.anyio
async def test_every_migration_has_a_nonempty_downgrade() -> None:
    """Откат каждой миграции обязан существовать и быть непустым.

    Миграция с пустым downgrade() — не откат, а декорация: она проходит
    проверку «вперёд», но оставляет базу неоткатываемой.
    """

    versions_dir = PROJECT_ROOT / "migrations" / "versions"
    migration_files = sorted(versions_dir.glob("*.py"))
    assert len(migration_files) >= 6, "в ЛР 4А миграций не меньше шести"

    for migration_file in migration_files:
        source = migration_file.read_text()
        assert "def downgrade() -> None:" in source, f"{migration_file.name}: нет отката"
        # Между downgrade и следующим def/EOF должны быть действия
        downgrade_body = source.split("def downgrade() -> None:")[1]
        downgrade_body = downgrade_body.split("\ndef ")[0]
        assert "op." in downgrade_body, f"{migration_file.name}: откат пуст"
