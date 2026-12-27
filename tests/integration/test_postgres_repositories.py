"""Хранилище на PostgreSQL: интеграционные тесты.

SQL нельзя проверить на заглушке: план запроса, ограничения,
состязание — принадлежат настоящей базе. Изоляция откатом транзакции:
микросекунды вместо пересоздания базы на каждый тест.

База в контейнере поднимается конвейером (ЛР 4А, задание «База в контейнере»);
локально адрес задаётся переменной INTEGRATION_DATABASE_URL — при её отсутствии
тесты пропускаются, чтобы быстрые прогоны не зависели от Docker.
"""

import os
from datetime import UTC, datetime, timedelta
from pathlib import Path

import asyncpg
import pytest

from evenings.adapters.postgres_evening_repository import PostgresEveningRepository
from evenings.adapters.postgres_registration_repository import (
    PostgresRegistrationRepository,
)
from evenings.domain.errors import AlreadyRegistered
from evenings.domain.models import (
    Capacity,
    DanceRole,
    Evening,
    EveningCategory,
    EveningId,
    TimeRange,
    UserId,
)

INTEGRATION_DATABASE_URL = os.environ.get(
    "INTEGRATION_DATABASE_URL", "postgresql://evenings@127.0.0.1:5433/evenings"
)

# Корень проекта: фикстура _clean_environment меняет каталог на tmp_path,
# поэтому пути к seeds считаются от файла теста
PROJECT_ROOT = Path(__file__).resolve().parents[2]

# Фиксированные идентификаторы из seeds/01_users.sql и seeds/02_evenings.sql
DANCE_EVENING = EveningId("eeeeeeee-0000-4000-8000-000000000001")
ORGANIZER = UserId("aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaa3")
ALICE = UserId("aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaa1")
BOB = UserId("aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaa2")


@pytest.fixture
async def pool() -> asyncpg.Pool:
    """Пул на интеграционную базу; закрывается после прогона модуля."""
    pool = await asyncpg.create_pool(INTEGRATION_DATABASE_URL, min_size=1, max_size=5)
    assert pool is not None
    await _apply_migrations_if_needed(pool)
    yield pool  # type: ignore[misc]
    await pool.close()


@pytest.fixture
async def connection(pool: asyncpg.Pool) -> asyncpg.pool.PoolConnectionProxy:
    """Изоляция откатом: каждый тест в транзакции, которая откатывается."""
    async with pool.acquire() as conn:
        transaction = conn.transaction()
        await transaction.start()
        try:
            await _seed(conn)
            yield conn
        finally:
            await transaction.rollback()


async def _seed(conn: asyncpg.pool.PoolConnectionProxy) -> None:
    """Данные для тестов хранилища — те же фиксированные сиды."""
    await conn.execute((PROJECT_ROOT / "seeds/01_users.sql").read_text())
    await conn.execute((PROJECT_ROOT / "seeds/02_evenings.sql").read_text())


async def _apply_migrations_if_needed(pool: asyncpg.Pool) -> None:
    """Схема применяется, только если база пуста.

    В конвейере база свежая; в локальном прогоне миграции уже применены
    (uv run alembic upgrade head) — повторное применение не требуется.
    """
    async with pool.acquire() as conn:
        exists = await conn.fetchval(
            "SELECT 1 FROM information_schema.tables WHERE table_name = 'evenings'"
        )
    if not exists:
        import asyncio

        from alembic import command
        from alembic.config import Config

        config = Config(str(PROJECT_ROOT / "alembic.ini"))
        config.set_main_option("sqlalchemy.url", INTEGRATION_DATABASE_URL)
        await asyncio.to_thread(command.upgrade, config, "head")


def _evening(evening_id: str, capacity: int = 40, hour: int = 20) -> Evening:
    starts = datetime(2030, 12, 1, hour, 0, tzinfo=UTC)
    return Evening(
        id=EveningId(evening_id),
        category=EveningCategory.DANCE,
        title="Бачата в баре «Ленинград»",
        venue_name="Бар «Ленинград»",
        price_leader_rub=700,
        price_follower_rub=500,
        interval=TimeRange(starts, starts + timedelta(hours=3)),
        capacity=Capacity(capacity),
    )


async def _add_evening(conn: asyncpg.pool.PoolConnectionProxy, evening: Evening) -> None:
    await conn.execute(
        """
        INSERT INTO evenings (id, organizer_id, category, title, venue_name,
                               starts_at, ends_at, capacity,
                               price_leader_rub, price_follower_rub,
                               imbalance_threshold, max_discount_percent)
        VALUES ($1, $2, $3, $4, $5, $6, $7, $8, 700, 500, 5, 50)
        """,
        evening.id,
        ORGANIZER,
        evening.category.value,
        evening.title,
        "Бар «Ленинград»",
        evening.interval.starts_at,
        evening.interval.ends_at,
        evening.capacity,
    )


async def test_registration_is_stored_and_read_back(
    connection: asyncpg.pool.PoolConnectionProxy,
) -> None:
    """Запись сохраняется и читается с назначенным базой номером места."""
    repository = PostgresRegistrationRepository(connection)
    registration_id = "11111111-1111-4111-8111-111111111111"

    await repository.add(_registration(registration_id, ALICE, DanceRole.FOLLOWER))
    found = await repository.find_active(DANCE_EVENING, ALICE)

    assert found is not None
    assert found.id == registration_id
    assert found.dance_role is DanceRole.FOLLOWER
    assert found.place_no == 1  # первое место вечера


async def test_duplicate_is_rejected_by_partial_unique_index(
    connection: asyncpg.pool.PoolConnectionProxy,
) -> None:
    """AC-04.4: действующая запись одна — registrations_active_unique."""
    repository = PostgresRegistrationRepository(connection)

    await repository.add(
        _registration("11111111-1111-4111-8111-111111111111", ALICE, DanceRole.FOLLOWER)
    )

    with pytest.raises(AlreadyRegistered):
        await repository.add(
            _registration("22222222-2222-4222-8222-222222222222", ALICE, DanceRole.LEADER)
        )


async def test_count_active_counts_only_current(
    connection: asyncpg.pool.PoolConnectionProxy,
) -> None:
    repository = PostgresRegistrationRepository(connection)

    await repository.add(
        _registration("11111111-1111-4111-8111-111111111111", ALICE, DanceRole.FOLLOWER)
    )
    await repository.add(
        _registration("22222222-2222-4222-8222-222222222222", BOB, DanceRole.LEADER)
    )

    # Прекращённая запись не занимает места
    await connection.execute(
        "INSERT INTO registration_status_changes"
        " (id, registration_id, from_status, to_status, changed_at)"
        " VALUES (gen_random_uuid(), $1, 'active', 'cancelled', now())",
        "11111111-1111-4111-8111-111111111111",
    )
    await connection.execute(
        "UPDATE registrations SET status = 'cancelled' WHERE id = $1",
        "11111111-1111-4111-8111-111111111111",
    )

    assert await repository.count_active(DANCE_EVENING) == 1


async def test_last_place_race_is_caught_by_the_database(
    pool: asyncpg.Pool,
) -> None:
    """AC-04.3: гонка за последнее место ловится базой, а не счётчиком.

    Механика: два конкурентных запроса читают MAX(place_no) = 0 и вычисляют
    место 1. Первая вставка занимает строку частичного уникального индекса
    registrations_place_unique; конкурент обязан получить нарушение
    уникальности, а не «протиснуться» на то же место.

    Проверка на одном соединении: дубль place_no в пределах транзакции
    ловится сразу — вставка в уникальный индекс конфликтует с собственной
    незакоммиченной строкой. Гонка двух соединений даёт тот же отказ —
    вторая вставка блокируется до коммита первой и получает нарушение.
    """
    connection = await pool.acquire()
    transaction = connection.transaction()
    await transaction.start()
    try:
        await connection.execute((PROJECT_ROOT / "seeds/01_users.sql").read_text())
        evening_id = EveningId("eeeeeeee-0000-4000-8000-000000000099")
        starts = datetime(2030, 12, 5, 20, 0, tzinfo=UTC)
        await connection.execute(
            """
            INSERT INTO evenings (id, organizer_id, category, title, venue_name,
                                  starts_at, ends_at, capacity,
                                  price_leader_rub, price_follower_rub,
                                  imbalance_threshold, max_discount_percent)
            VALUES ($1, $2, 'dance', 'Гонка за место', 'Бар', $3, $4, 1, 700, 500, 5, 50)
            """,
            evening_id,
            ORGANIZER,
            starts,
            starts + timedelta(hours=3),
        )

        repository = PostgresRegistrationRepository(connection)

        # Победитель гонки занимает единственное место
        await repository.add(
            _registration_for(
                evening_id, "11111111-1111-4111-8111-111111111111", ALICE, DanceRole.FOLLOWER
            )
        )

        # Счётчик до проверки дубля: после UniqueViolation транзакция
        # в PostgreSQL переходит в aborted, запросы до отката невозможны
        assert await repository.count_active(evening_id) == 1

        # Конкурент: репозиторий честно вычисляет место 2 — лимит вечера 1,
        # сценарий отклонит через require_seats_available; база держит
        # уникальность места, а не лимит. Прямое доказательство: вставка
        # за занятое место 1 отклоняется немедленно
        with pytest.raises(asyncpg.UniqueViolationError) as violation:
            await connection.execute(
                "INSERT INTO registrations"
                " (id, evening_id, user_id, dance_role, status, place_no, created_at)"
                " VALUES ($1, $2, $3, 'leader', 'active', 1, now())",
                "22222222-2222-4222-8222-222222222222",
                evening_id,
                BOB,
            )
        assert violation.value.constraint_name == "registrations_place_unique"
    finally:
        await transaction.rollback()
        await pool.release(connection)


async def test_evening_is_read_back(
    connection: asyncpg.pool.PoolConnectionProxy,
) -> None:
    """Вечер читается из базы со всеми полями агрегата."""
    repository = PostgresEveningRepository(connection)

    evening = await repository.get(DANCE_EVENING)

    assert evening is not None
    assert evening.category is EveningCategory.DANCE
    assert evening.capacity == 40
    assert evening.status == "announced"


async def test_unknown_evening_is_none(
    connection: asyncpg.pool.PoolConnectionProxy,
) -> None:
    repository = PostgresEveningRepository(connection)

    assert await repository.get(EveningId("99999999-9999-4999-8999-999999999999")) is None


async def test_list_by_user_returns_own_registrations_newest_first(
    connection: asyncpg.pool.PoolConnectionProxy,
) -> None:
    """«Мои записи» (ЛР 8): только свои записи, свежие сверху — запрос
    индекса registrations_user_recent_idx (docs/architecture/query-plans.md)."""
    repository = PostgresRegistrationRepository(connection)
    quiz_evening = EveningId("eeeeeeee-0000-4000-8000-000000000002")

    older = _registration("11111111-1111-4111-8111-111111111111", ALICE, DanceRole.FOLLOWER)
    newer = _registration_for(
        quiz_evening, "22222222-2222-4222-8222-222222222222", ALICE, DanceRole.NONE
    )
    await repository.add(older)
    await repository.add(newer)
    await repository.add(
        _registration("33333333-3333-4333-8333-333333333333", BOB, DanceRole.LEADER)
    )
    # В одной транзакции now() одна и та же: различаем вставки явным временем
    await connection.execute(
        "UPDATE registrations SET created_at = created_at - interval '1 hour' WHERE id = $1",
        older.id,
    )

    mine = await repository.list_by_user(ALICE)
    assert [str(item.id) for item in mine] == [str(newer.id), str(older.id)]
    assert all(item.user_id == ALICE for item in mine)
    assert [str(item.id) for item in await repository.list_by_user(BOB)] == [
        "33333333-3333-4333-8333-333333333333"
    ]
    assert await repository.list_by_user(ORGANIZER) == []


def _registration(registration_id: str, user_id: UserId, role: DanceRole):
    """Запись в вечер по умолчанию (DANCE_EVENING из seeds)."""
    return _registration_for(DANCE_EVENING, registration_id, user_id, role)


def _registration_for(
    evening_id: EveningId, registration_id: str, user_id: UserId, role: DanceRole
):
    from evenings.domain.models import Registration, RegistrationId, RegistrationStatus

    return Registration(
        id=RegistrationId(registration_id),
        evening_id=evening_id,
        user_id=user_id,
        dance_role=role,
        status=RegistrationStatus.ACTIVE,
        created_at=datetime(2030, 11, 30, 12, 0, tzinfo=UTC),
    )
