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

    async def add(self, evening: Evening) -> None:
        """Создание вечера (ЛР 4Б, FR-03); пересечение проверит база (AC-03.6)."""
        self._evenings[evening.id] = evening

    async def list_announced(self, category: str | None) -> list[Evening]:
        from evenings.domain.models import EveningStatus

        evenings = [
            e
            for e in self._evenings.values()
            if e.status is EveningStatus.ANNOUNCED
            and (category is None or e.category.value == category)
        ]
        return sorted(evenings, key=lambda e: e.interval.starts_at)
