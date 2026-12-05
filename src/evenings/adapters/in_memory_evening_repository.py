"""Evenings in memory. Doubles the real repository since ЛР 4.

Реальная (PostgreSQL) с ЛР 4А; остаётся для быстрых тестов сценария.
Методы асинхронные, как у порта.
"""

from collections.abc import Iterable

from evenings.domain.models import Evening, EveningId


class InMemoryEveningRepository:
    """Storage in memory. Seeded through the constructor, not baked in."""

    def __init__(self, seed: Iterable[Evening] = ()) -> None:
        self._evenings: dict[EveningId, Evening] = {evening.id: evening for evening in seed}

    async def get(self, evening_id: EveningId) -> Evening | None:
        return self._evenings.get(evening_id)
