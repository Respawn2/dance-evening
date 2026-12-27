"""Афиша вечеров с кешем рядом (ЛР 6А, шаг 4).

NFR-01 и ADR-0005: повторные запросы афиши обслуживаются из кеша,
срок жизни из настроек; «кеш рядом» — при отказе кеша чтение идёт
в базу (промах), а не в отказ запроса.
"""

from typing import Any

import structlog

from evenings.domain.models import Evening
from evenings.ports.cache import Cache
from evenings.ports.repository import EveningRepository

# Ключ кеша афиши: одна запись на фильтр категории (None — вся афиша)
AFFICHES_KEY = "affiches:all"


class AfficheQuery:
    """Афиша вечеров. Кешируется по ADR-0005: TTL из настроек.

    Репозиторий привязывается на запрос (bind): хранилище у каждого
    запроса своё (UnitOfWork), кеш и срок жизни — одни на процесс.
    """

    def __init__(self, cache: Cache, ttl_seconds: int) -> None:
        self._cache = cache
        self._ttl = ttl_seconds
        self._repository: EveningRepository | None = None

    def bind(self, repository: EveningRepository) -> None:
        """Привязать репозиторий хранилища текущего запроса."""
        self._repository = repository

    async def announced(self, category: str | None = None) -> list[Evening]:
        """Список объявленных вечеров; категория — точный фильтр."""
        assert self._repository is not None, "bind() must be called first"
        key = AFFICHES_KEY if category is None else f"affiches:{category}"

        cached = await self._cache.get(key)
        if cached is not None:
            structlog.get_logger().debug("cache_hit", key=key)
            return [_from_cached(item) for item in cached]

        structlog.get_logger().debug("cache_miss", key=key)
        evenings = await self._repository.list_announced(category)
        await self._cache.set(key, [_to_cached(e) for e in evenings], ttl=self._ttl)
        return evenings


def _to_cached(evening: Evening) -> dict[str, Any]:
    return {
        "id": evening.id,
        "organizer_id": evening.organizer_id,
        "category": evening.category.value,
        "title": evening.title,
        "venue_name": evening.venue_name,
        "starts_at": evening.interval.starts_at.isoformat(),
        "ends_at": evening.interval.ends_at.isoformat(),
        "capacity": evening.capacity,
        "price_leader_rub": evening.price_leader_rub,
        "price_follower_rub": evening.price_follower_rub,
        "status": evening.status.value,
    }


def _from_cached(item: dict[str, Any]) -> Evening:
    from datetime import datetime

    from evenings.domain.models import (
        Capacity,
        EveningCategory,
        EveningId,
        EveningStatus,
        TimeRange,
        UserId,
    )

    return Evening(
        id=EveningId(str(item["id"])),
        organizer_id=UserId(str(item["organizer_id"])) if item.get("organizer_id") else None,
        category=EveningCategory(str(item["category"])),
        title=str(item["title"]),
        venue_name=str(item["venue_name"]),
        interval=TimeRange(
            datetime.fromisoformat(str(item["starts_at"])),
            datetime.fromisoformat(str(item["ends_at"])),
        ),
        capacity=Capacity(int(item["capacity"])),
        price_leader_rub=int(item["price_leader_rub"]),
        price_follower_rub=int(item["price_follower_rub"]),
        status=EveningStatus(str(item["status"])),
    )
