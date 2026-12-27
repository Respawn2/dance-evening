"""Отметки обработанных событий в Valkey (ЛР 6А, шаг 4).

Отказ — исключение, а не промах: как valkey_cache.py обращается
к тому же хранилищу, поведение противоположное.
"""

import structlog
from redis.asyncio import Redis
from redis.exceptions import ConnectionError as CacheConnectionError
from redis.exceptions import TimeoutError as CacheTimeoutError

from evenings.ports.processed_events import Claim
from evenings.workers.errors import TransientFailure

# Те же клиентские ошибки, что в valkey_cache.py; здесь они
# перевыбрасываются, а не проглатываются
_FAILURES = (CacheConnectionError, CacheTimeoutError)

LEASE, DONE = b"in_progress", b"done"


class ValkeyProcessedEvents:
    def __init__(self, client: Redis) -> None:
        self._client = client

    @staticmethod
    def _key(event_id: str) -> str:
        return f"processed:{event_id}"

    async def claim(self, event_id: str, lease_seconds: int) -> Claim:
        key = self._key(event_id)
        try:
            # Проверка и установка одной операцией: разрыв на «проверить,
            # затем установить» даёт состязание двух обработчиков,
            # оба считают себя первыми
            if await self._client.set(key, LEASE, ex=lease_seconds, nx=True):
                return Claim.NEW
            state = await self._client.get(key)
        except _FAILURES as error:
            raise _unavailable(error) from error
        # None: аренда истекла между двумя вызовами — взглянуть позже
        return Claim.DONE if state == DONE else Claim.IN_PROGRESS

    async def mark_done(self, event_id: str, keep_seconds: int) -> None:
        try:
            await self._client.set(self._key(event_id), DONE, ex=keep_seconds)
        except _FAILURES as error:
            raise _unavailable(error) from error

    async def release(self, event_id: str) -> None:
        try:
            await self._client.delete(self._key(event_id))
        except _FAILURES as error:
            raise _unavailable(error) from error


def _unavailable(error: Exception) -> TransientFailure:
    # Без дедупликации обработчик может сработать дважды: не обрабатывать,
    # повторить позже. Дубль хуже задержки
    structlog.get_logger().error("dedup_store_unavailable", error=str(error))
    return TransientFailure("deduplication store unavailable")
