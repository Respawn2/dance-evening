"""Интерфейс публикации событий (ЛР 6А, шаг 2).

Сценарий зависит от интерфейса, а не от брокера — та же подстановка
через границу, что и с хранилищами (ЛР 3Б).
"""

from typing import Protocol

from evenings.domain.events import DomainEvent


class EventBus(Protocol):
    async def publish(self, event: DomainEvent) -> None: ...
