"""Evening repository on PostgreSQL: SQL by hand.

Чтение перевода строки в объекты; писать вечер в этой работе не требуется
(создание вечера — операция из ЛР 4Б, ресурс evenings). Значения —
подстановкой $1; склейка строк запрещена конвейером.
"""

import asyncpg

from evenings.domain.models import (
    Capacity,
    Evening,
    EveningCategory,
    EveningId,
    EveningStatus,
    TimeRange,
)

_SELECT = """
    SELECT id, category, title, starts_at, ends_at, capacity, status
      FROM evenings
     WHERE id = $1
"""


def _row_to_evening(row: asyncpg.Record) -> Evening:
    return Evening(
        id=EveningId(str(row["id"])),
        category=EveningCategory(row["category"]),
        title=row["title"],
        interval=TimeRange(row["starts_at"], row["ends_at"]),
        capacity=Capacity(int(row["capacity"])),
        status=EveningStatus(row["status"]),
    )


class PostgresEveningRepository:
    """Реализация EveningRepository поверх соединения asyncpg."""

    def __init__(self, connection: asyncpg.pool.PoolConnectionProxy) -> None:
        self._connection = connection

    async def get(self, evening_id: EveningId) -> Evening | None:
        row = await self._connection.fetchrow(_SELECT, evening_id)
        return _row_to_evening(row) if row is not None else None
