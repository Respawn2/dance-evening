"""Хранилище отметок обработанных событий (ЛР 6А, шаг 2).

Поведение при отказе противоположно кешу — временный отказ с повтором, —
поэтому интерфейс отдельный: по интерфейсу видно, чего ждать при отказе
Valkey. Не копия данных базы — названное исключение из правила кеша
(async-decisions.md).
"""

from enum import Enum
from typing import Protocol


class Claim(Enum):
    NEW = "new"  # эта доставка держит аренду
    IN_PROGRESS = "in_progress"  # аренда у другой доставки, или держала и умерла
    DONE = "done"  # обработано ранее: повторная доставка


class ProcessedEvents(Protocol):
    async def claim(self, event_id: str, lease_seconds: int) -> Claim:
        """Захватить аренду одной операцией, или сообщить, у кого событие."""
        ...

    async def mark_done(self, event_id: str, keep_seconds: int) -> None: ...

    async def release(self, event_id: str) -> None:
        """Сбросить аренду после неудачи, чтобы повтор не ждал её истечения."""
        ...
