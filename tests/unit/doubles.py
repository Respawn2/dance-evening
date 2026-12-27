"""Hand-written test doubles. Conformance to the protocols is checked by mypy."""

from datetime import datetime

from evenings.domain.events import DomainEvent
from evenings.domain.models import RegistrationId


class FixedClock:
    """Stub: returns the moment given to it."""

    def __init__(self, moment: datetime) -> None:
        self._moment = moment

    def now(self) -> datetime:
        return self._moment


class SequentialIds:
    """Stub: predictable identifiers r-1, r-2, …"""

    def __init__(self) -> None:
        self._counter = 0

    def next_id(self) -> RegistrationId:
        self._counter += 1
        return RegistrationId(f"r-{self._counter}")


class SpyEventBus:
    """Spy: records published events so the test can assert on them (ЛР 6А)."""

    def __init__(self) -> None:
        self.published: list[object] = []

    async def publish(self, event: DomainEvent) -> None:
        self.published.append(event)


class FailingEventBus:
    """Stub for the failure path: the broker is down (AC-10.2, ЛР 6А)."""

    async def publish(self, event: DomainEvent) -> None:
        raise RuntimeError("broker is down")
