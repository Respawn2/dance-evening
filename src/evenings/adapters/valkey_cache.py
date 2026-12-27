"""Кеш над Valkey (ЛР 6А, шаг 4). Отказ кеша — промах, не отказ запроса."""

import json
from typing import Any

import structlog
from redis.asyncio import Redis
from redis.exceptions import ConnectionError as CacheConnectionError
from redis.exceptions import TimeoutError as CacheTimeoutError

_FAILURES = (CacheConnectionError, CacheTimeoutError)


class ValkeyCache:
    def __init__(self, client: Redis) -> None:
        self._client = client

    async def get(self, key: str) -> Any | None:
        try:
            raw = await self._client.get(key)
        except _FAILURES as error:
            structlog.get_logger().warning("cache_unavailable", op="get", error=str(error))
            return None  # промах, а не отказ запроса
        return json.loads(raw) if raw else None

    async def set(self, key: str, value: Any, ttl: int) -> None:
        try:
            await self._client.set(key, json.dumps(value), ex=ttl)
        except _FAILURES as error:
            structlog.get_logger().warning("cache_unavailable", op="set", error=str(error))

    async def delete(self, *keys: str) -> None:
        try:
            await self._client.delete(*keys)
        except _FAILURES as error:
            # Несработавший сброс оставляет расхождение до истечения срока
            # жизни — это и есть цена, записанная в ADR-0005
            structlog.get_logger().warning("cache_invalidation_failed", keys=keys, error=str(error))
