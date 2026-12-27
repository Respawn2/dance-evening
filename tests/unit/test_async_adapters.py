import json
from datetime import UTC, datetime
from typing import Any, ClassVar

import pytest
from redis.exceptions import ConnectionError as CacheConnectionError

from evenings.adapters.rabbitmq_consumer import _kind, next_delay
from evenings.adapters.valkey_cache import ValkeyCache
from evenings.adapters.valkey_processed_events import ValkeyProcessedEvents
from evenings.ports.processed_events import Claim
from evenings.workers.cache_invalidator import CACHE_INVALIDATION_BINDINGS, CacheInvalidationHandler
from evenings.workers.errors import PermanentFailure, TransientFailure
from evenings.workers.notifier import (
    NotificationHandler,
    RegistrationCreatedPayload,
    RegistrationWithdrawnPayload,
    _body,
    _subject,
)


class MemoryCache:
    def __init__(self) -> None:
        self.store: dict[str, str] = {}

    async def get(self, key: str) -> str | None:
        return self.store.get(key)

    async def set(self, key: str, value: Any, ttl: int) -> None:
        self.store[key] = json.dumps(value)

    async def delete(self, *keys: str) -> None:
        for key in keys:
            self.store.pop(key, None)


class KnownUsers:
    class Visitor:
        email = "alice@example.com"

    async def find_by_id(self, user_id: Any) -> Visitor | None:
        return self.Visitor()


class Mail:
    def __init__(self) -> None:
        self.sent: list[tuple[str, str, str]] = []

    async def send(self, to: str, subject: str, body: str) -> None:
        self.sent.append((to, subject, body))


@pytest.mark.asyncio
async def test_cache_invalidation_deletes_only_known_evening() -> None:
    cache = MemoryCache()
    cache.store["attendance:e-1"] = "{}"
    handler = CacheInvalidationHandler(cache)

    await handler.handle("registration.created", {"evening_id": "e-1"})
    await handler.handle("other.event", {"evening_id": "e-2"})
    await handler.handle("registration.cancelled", {})

    assert cache.store == {}
    assert set(CACHE_INVALIDATION_BINDINGS) == {
        "registration.created",
        "registration.cancelled",
        "registration.withdrawn",
    }


def test_notification_subject_and_body() -> None:
    created = RegistrationCreatedPayload(
        registration_id="r-1",
        evening_id="e-1",
        user_id="u-1",
        starts_at=datetime(2030, 11, 15, 20, tzinfo=UTC),
        ends_at=datetime(2030, 11, 15, 23, tzinfo=UTC),
    )
    withdrawn = RegistrationWithdrawnPayload(
        **created.model_dump(),
        reason="вечер перенесён",
        withdrawn_by="u-admin",
    )

    assert _subject(created) == "Запись подтверждена"
    assert _subject(withdrawn) == "Запись снята"
    assert "указано" not in _body(created)
    assert "вечер перенесён" in _body(withdrawn)


@pytest.mark.asyncio
async def test_notification_handler_skips_unknown_and_malformed() -> None:
    mail = Mail()
    handler = NotificationHandler(KnownUsers(), mail)

    await handler.handle("registration.cancelled", {})

    with pytest.raises(PermanentFailure, match="malformed payload"):
        await handler.handle("registration.created", {})
    assert mail.sent == []


@pytest.mark.asyncio
async def test_notification_handler_sends_created_and_withdrawn() -> None:
    mail = Mail()
    handler = NotificationHandler(KnownUsers(), mail)
    payload = {
        "registration_id": "r-1",
        "evening_id": "e-1",
        "user_id": "u-1",
        "starts_at": "2030-11-15T20:00:00+00:00",
        "ends_at": "2030-11-15T23:00:00+00:00",
    }

    await handler.handle("registration.created", payload)
    await handler.handle(
        "registration.withdrawn",
        {**payload, "reason": "по обстоятельствам", "withdrawn_by": "admin"},
    )

    assert len(mail.sent) == 2


@pytest.mark.asyncio
async def test_notification_handler_rejects_unknown_visitor() -> None:
    class NoUsers:
        async def find_by_id(self, user_id: Any) -> None:
            return None

    handler = NotificationHandler(NoUsers(), Mail())
    with pytest.raises(PermanentFailure, match="unknown visitor"):
        await handler.handle(
            "registration.created",
            {
                "registration_id": "r-1",
                "evening_id": "e-1",
                "user_id": "u-missing",
                "starts_at": "2030-11-15T20:00:00+00:00",
                "ends_at": "2030-11-15T23:00:00+00:00",
            },
        )


class RedisFake:
    def __init__(self) -> None:
        self.values: dict[str, bytes | str] = {}
        self.fail = False

    async def set(self, key: str, value: Any, **kwargs: Any) -> bool:
        if self.fail:
            raise CacheConnectionError("down")
        if kwargs.get("nx") and key in self.values:
            return False
        self.values[key] = value
        return True

    async def get(self, key: str) -> bytes | str | None:
        if self.fail:
            raise CacheConnectionError("down")
        return self.values.get(key)

    async def delete(self, *keys: str) -> int:
        if self.fail:
            raise CacheConnectionError("down")
        deleted = sum(key in self.values for key in keys)
        for key in keys:
            self.values.pop(key, None)
        return deleted


@pytest.mark.asyncio
async def test_processed_events_claim_and_mark_done() -> None:
    client = RedisFake()
    events = ValkeyProcessedEvents(client)  # type: ignore[arg-type]

    assert await events.claim("e-1", lease_seconds=60) is Claim.NEW
    assert await events.claim("e-1", lease_seconds=60) is Claim.IN_PROGRESS
    await events.mark_done("e-1", keep_seconds=120)
    assert await events.claim("e-1", lease_seconds=60) is Claim.DONE
    await events.release("e-1")
    assert await events.claim("e-1", lease_seconds=60) is Claim.NEW


@pytest.mark.asyncio
async def test_processed_events_convert_cache_failures() -> None:
    client = RedisFake()
    client.fail = True
    events = ValkeyProcessedEvents(client)  # type: ignore[arg-type]

    with pytest.raises(TransientFailure):
        await events.claim("e-1", lease_seconds=60)
    with pytest.raises(TransientFailure):
        await events.mark_done("e-1", keep_seconds=120)
    with pytest.raises(TransientFailure):
        await events.release("e-1")


@pytest.mark.asyncio
async def test_valkey_cache_handles_values_and_failures() -> None:
    client = RedisFake()
    cache = ValkeyCache(client)  # type: ignore[arg-type]

    assert await cache.get("missing") is None
    await cache.set("e-1", {"ok": True}, ttl=10)
    assert await cache.get("e-1") == {"ok": True}
    await cache.delete("e-1")
    assert await cache.get("e-1") is None

    client.fail = True
    assert await cache.get("e-1") is None
    await cache.set("e-1", {"ok": True}, ttl=10)
    await cache.delete("e-1")


def test_consumer_helpers() -> None:
    class Message:
        headers: ClassVar[dict[str, str]] = {"x-original-routing-key": "registration.created"}
        routing_key = "evenings.notifications"

    delay = next_delay(0)
    assert 0 <= delay <= 1
    assert _kind(Message()) == "registration.created"  # type: ignore[arg-type]
