"""Composition root: the single place where implementations are chosen.

It belongs to the delivery layer: it wires FastAPI dependencies,
and domain/ and services/ must not know about the framework (ADR-0003).

С ЛР 4А сценарий собирается на хранилище PostgreSQL: пул живёт в состоянии
приложения (lifespan, ADR-0006), а границу транзакции открывает обработчик
контекстом UnitOfWork. Быстрые тесты по-прежнему собирают сценарий
на хранилище в памяти: один MemoryStore на процесс, чтобы состояние
переживало запросы.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

from evenings.adapters.in_memory_evening_repository import InMemoryEveningRepository
from evenings.adapters.in_memory_registration_repository import (
    InMemoryRegistrationRepository,
)
from evenings.adapters.pool import UnitOfWork
from evenings.adapters.system_clock import SystemClock, UuidIdGenerator
from evenings.domain.events import DomainEvent
from evenings.ports.event_bus import EventBus
from evenings.services.policies import policy_for
from evenings.services.registration_service import RegistrationService


class MemoryStore:
    """Быстрое хранилище для тестов: микросекунды против миллисекунд.

    Подписано под форму UnitOfWork (async-контекст с полями
    evenings_repository и registrations_repository): корень композиции
    выбирает хранилище, не меняя сценарий; «транзакция» в памяти —
    сам объект, закрывается без действий.
    """

    def __init__(self) -> None:
        self.evenings_repository = InMemoryEveningRepository()
        self.registrations_repository = InMemoryRegistrationRepository()

    async def __aenter__(self) -> MemoryStore:
        return self

    async def __aexit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        return None


def registration_service(
    store: MemoryStore | UnitOfWork, events: EventBus | None = None
) -> RegistrationService:
    """Сценарий на репозиториях хранилища: форма общая, реализация — дело выбора.

    events — шина для сценария: событие публикуется после фиксации
    транзакции (AfterCommitEventBus, ЛР 6А), поэтому передаётся
    отложенная шина, а не брокер. Без шины (None) — публикация
    в никуда: быстрые тесты без брокера.
    """
    return RegistrationService(
        evenings=store.evenings_repository,
        registrations=store.registrations_repository,
        clock=SystemClock(),
        ids=UuidIdGenerator(),
        events=events if events is not None else _NullEventBus(),
        policy_for=policy_for,
    )


class _NullEventBus:
    """Публикация в никуда: сценарий не требует брокера (быстрые тесты)."""

    async def publish(self, event: DomainEvent) -> None:
        return None


class StoreFactory:
    """Фабрика хранилищ запроса: корень композиции решает один раз при старте.

    PostgreSQL: каждый запрос открывает UnitOfWork на соединении из пула —
    своя транзакция (ADR-0006). Память: один MemoryStore на процесс —
    состояние переживает запросы, как раньше переживал кеш корня композиции.
    """

    def __init__(self, use_database: bool, database_url: str) -> None:
        self._use_database = use_database
        self._database_url = database_url
        self._pool: Any = None
        self._memory: MemoryStore | None = None

    async def open(self) -> None:
        if self._use_database:
            from evenings.adapters.pool import create_pool

            # asyncpg >= 0.30: create_pool — корутина, пул готов сразу
            self._pool = await create_pool(self._database_url)

    async def close(self) -> None:
        if self._pool is not None:
            await self._pool.close()

    @asynccontextmanager
    async def __call__(self) -> AsyncIterator[MemoryStore | UnitOfWork]:
        if self._use_database:
            async with UnitOfWork(self._pool) as unit_of_work:
                yield unit_of_work
        else:
            if self._memory is None:
                self._memory = MemoryStore()
            yield self._memory


def store_factory(use_database: bool, database_url: str) -> StoreFactory:
    """Точка выбора хранилища для create_app."""
    return StoreFactory(use_database, database_url)


__all__ = [
    "MemoryStore",
    "StoreFactory",
    "UnitOfWork",
    "registration_service",
    "store_factory",
]
