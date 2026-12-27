"""Отложенная публикация: события ждут фиксации транзакции (ЛР 6А, шаг 3).

Сценарий публикует внутри транзакции; брокера ничего не достигает, пока
фабрика её не зафиксировала. Откаченная транзакция сбрасывает события:
оповещения о несуществующей записи не бывает.
"""

from evenings.domain.events import DomainEvent
from evenings.ports.event_bus import EventBus


class AfterCommitEventBus:
    """EventBus для сценария: события ждут фиксации транзакции."""

    def __init__(self, target: EventBus) -> None:
        self._target = target
        self._pending: list[DomainEvent] = []

    async def publish(self, event: DomainEvent) -> None:
        self._pending.append(event)

    async def flush(self) -> None:
        pending, self._pending = self._pending, []
        for event in pending:
            await self._target.publish(event)  # отказ брокера записан в журнал (шаг 9)
