"""Unit of work: transaction boundary owned by the composition root.

Сценарий не знает о транзакциях: он зовёт методы хранилищ, а «сделать атомарно»
и «подтвердить» решает корень композиции. Один сценарий — одна транзакция:
половина записи без места не существует. Пул и границы транзакции здесь же —
«граница», о которой говорит ADR-0006, а не деталь, размытая по сценариям.
"""

from __future__ import annotations

from typing import Any

import asyncpg

from evenings.adapters.postgres_evening_repository import PostgresEveningRepository
from evenings.adapters.postgres_registration_repository import (
    PostgresRegistrationRepository,
)
from evenings.adapters.postgres_users_repository import PostgresUsersRepository


class UnitOfWork:
    """Выдаёт репозитории на одном соединении и держит транзакцию.

    Форма та же, что у MemoryStore (поля evenings_repository
    и registrations_repository): корень композиции выбирает хранилище,
    не меняя сценарий.
    """

    def __init__(self, pool: asyncpg.Pool) -> None:
        self._pool = pool
        # Пул отдаёт PoolConnectionProxy — «соединение с обязанностью вернуть»;
        # репозиториям нужен лишь интерфейс Connection, что прокси и реализует
        self._connection: asyncpg.pool.PoolConnectionProxy
        self._transaction: asyncpg.transaction.Transaction
        self.evenings_repository: PostgresEveningRepository
        self.registrations_repository: PostgresRegistrationRepository
        self.users_repository: PostgresUsersRepository

    async def __aenter__(self) -> UnitOfWork:
        connection = await self._pool.acquire()
        transaction = connection.transaction()
        await transaction.start()
        # Локальные атрибуты — соединение и транзакция живут ровно
        # на контексте; __aexit__ закрывает то, что открывал __aenter__
        self._connection = connection
        self._transaction = transaction
        self.evenings_repository = PostgresEveningRepository(connection)
        self.registrations_repository = PostgresRegistrationRepository(connection)
        self.users_repository = PostgresUsersRepository(self._pool)
        return self

    async def __aexit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        try:
            if exc_type is None:
                await self._transaction.commit()
            else:
                await self._transaction.rollback()
        finally:
            await self._pool.release(self._connection)


def create_pool(database_url: str) -> asyncpg.Pool:
    """Пул соединений с таймаутом команды.

    Создаётся при старте, закрывается при остановке (lifespan): соединения —
    дорогий ресурс, жить дольше запроса (а переоткрываться на каждый) не должно.
    command_timeout спасает от зависшего запроса: без него один медленный
    запрос держит соединение и пул недоступен.

    min_size=0: первый запрос, а не старт, открывает соединение. Контейнер
    с недоступной базой всё равно поднимается и отвечает /health — живость
    процесса не зависит от базы (ADR-0005); готовность — отдельная
    проверка (ЛР 7).
    """
    return asyncpg.create_pool(
        database_url,
        command_timeout=10,
        min_size=0,
        max_size=10,
    )
