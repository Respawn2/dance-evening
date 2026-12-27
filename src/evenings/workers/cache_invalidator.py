"""Обработчик сброса кеша (ЛР 6А, шаг 5).

Идемпотентен по природе: удалить ключ дважды — то же, что один раз,
дедупликация не нужна (хотя и не мешала бы). Поэтому хранилище отметок
ему не передаётся (processed=None).
"""

from datetime import date, datetime, timedelta
from typing import Any

from evenings.ports.cache import Cache

# Все виды событий, меняющие состав: запись, отмена, снятие.
# Забытый вид — забытый сброс: состав показывал бы ушедшего участника
# до истечения срока жизни записи кеша
CACHE_INVALIDATION_BINDINGS = [
    "registration.created",
    "registration.cancelled",
    "registration.withdrawn",
]


def cache_key(evening_id: str) -> str:
    """Ключ кеша состава одного вечера."""
    return f"attendance:{evening_id}"


class CacheInvalidationHandler:
    def __init__(self, cache: Cache) -> None:
        self._cache = cache

    async def handle(self, routing_key: str, payload: dict[str, Any]) -> None:
        # Глубина защиты: очередь привязана ровно к этим ключам
        if routing_key not in CACHE_INVALIDATION_BINDINGS:
            return

        # Состав — по вечеру; событие несёт вечер целиком (шаг 2),
        # получатель не ходит за ним в базу
        evening_id = payload.get("evening_id")
        if not evening_id:
            return  # без вечера ключа не построить; вид известен — не отказ
        await self._cache.delete(cache_key(evening_id))


def _days_covered(starts_at: str, ends_at: str) -> list[date]:
    """Вечер может перейти полночь: затронуты обе даты.

    Типичный пропуск: бронь с 23:00 до 01:00 меняет две записи кеша.
    """
    start = datetime.fromisoformat(starts_at)
    end = datetime.fromisoformat(ends_at)
    days = [start.date()]
    day = start.date()
    while day < end.date():
        day += timedelta(days=1)
        days.append(day)
    return days
