"""Evening repository on PostgreSQL: SQL by hand.

Чтение перевода строки в объекты; писать вечер в этой работе не требуется
(создание вечера — операция из ЛР 4Б, ресурс evenings). Значения —
подстановкой $1; склейка строк запрещена конвейером.
"""

import asyncpg

from evenings.domain.errors import OrganizerOverlap
from evenings.domain.models import (
    Capacity,
    Evening,
    EveningCategory,
    EveningId,
    EveningStatus,
    TimeRange,
    UserId,
)

_INSERT = """
    INSERT INTO evenings (id, organizer_id, category, title, venue_name,
                          starts_at, ends_at, capacity,
                          price_leader_rub, price_follower_rub,
                          imbalance_threshold, max_discount_percent, status)
    VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13)
"""

_SELECT_ANNOUNCED = """
    SELECT id, organizer_id, category, title, venue_name, starts_at, ends_at,
           capacity, price_leader_rub, price_follower_rub, status
      FROM evenings
     WHERE status = 'announced' AND ($1::text IS NULL OR category = $1)
     ORDER BY starts_at
"""

_SELECT = """
    SELECT id, organizer_id, category, title, venue_name, starts_at, ends_at,
           capacity, price_leader_rub, price_follower_rub, status
      FROM evenings
     WHERE id = $1
"""


def _row_to_evening(row: asyncpg.Record) -> Evening:
    return Evening(
        id=EveningId(str(row["id"])),
        # Организатор — из строки базы: нужен ответу GET (organizer_id, uuid)
        organizer_id=UserId(str(row["organizer_id"])),
        category=EveningCategory(row["category"]),
        title=row["title"],
        venue_name=row["venue_name"],
        # У нетанцевальных вечеров парной цены нет (И-4): NULL в базе — 0
        # в объекте; одна цена остаётся в price_leader_rub.
        price_leader_rub=int(row["price_leader_rub"] or 0),
        price_follower_rub=int(row["price_follower_rub"] or 0),
        interval=TimeRange(row["starts_at"], row["ends_at"]),
        capacity=Capacity(int(row["capacity"])),
        status=EveningStatus(row["status"]),
    )


class PostgresEveningRepository:
    """Реализация EveningRepository поверх соединения asyncpg."""

    def __init__(self, connection: asyncpg.pool.PoolConnectionProxy) -> None:
        self._connection = connection

    async def list_announced(self, category: str | None) -> list[Evening]:
        rows = await self._connection.fetch(_SELECT_ANNOUNCED, category)
        return [_row_to_evening(row) for row in rows]

    async def get(self, evening_id: EveningId) -> Evening | None:
        row = await self._connection.fetchrow(_SELECT, evening_id)
        return _row_to_evening(row) if row is not None else None

    async def add(self, evening: Evening) -> None:
        """INSERT вечера; пересечение ловит evenings_no_organizer_overlap."""
        try:
            await self._connection.execute(
                _INSERT,
                evening.id,
                evening.organizer_id,
                evening.category.value,
                evening.title,
                evening.venue_name,
                evening.interval.starts_at,
                evening.interval.ends_at,
                evening.capacity,
                evening.price_leader_rub,
                evening.price_follower_rub,
                evening.imbalance_threshold,
                evening.max_discount_percent,
                evening.status.value,
            )
        except (asyncpg.UniqueViolationError, asyncpg.ExclusionViolationError) as error:
            # .UniqueViolation — повтор id; ExclusionViolation — пересечение
            # вечеров одного организатора (AC-03.6, evenings_no_organizer_overlap)
            raise OrganizerOverlap("вечера организатора пересекаются") from error
