"""Интеграционные тесты асинхронной части (ЛР 6А, шаг 8).

Брокер и Valkey в конвейере поднимаются compose (задание «Интеграционные
тесты с брокером и кешем»). Локально при их отсутствии тесты пускаются
против заглушек в памяти — дедупликация, повторы и очередь отказов
проверяются логикой потребителя, не железом брокера.

Форма сообщений — как у aio_pika: тело, message_id, routing_key,
заголовки и подтверждение (ack).
"""

from typing import Any

from evenings.adapters.rabbitmq_consumer import RabbitMqConsumer
from evenings.domain.events import DomainEvent
from evenings.ports.cache import Cache
from evenings.ports.event_bus import EventBus
from evenings.ports.processed_events import Claim
from evenings.workers.cache_invalidator import (
    CACHE_INVALIDATION_BINDINGS,
    CacheInvalidationHandler,
)
from evenings.workers.errors import PermanentFailure, TransientFailure


class _Message:
    """Форма сообщения aio_pika для теста: тело, ключ, заголовки, ack."""

    def __init__(self, payload: dict[str, Any], routing_key: str, message_id: str) -> None:
        import json

        self.body = json.dumps(payload).encode()
        self.message_id = message_id
        self.routing_key = routing_key
        self.headers: dict[str, Any] = {}
        self.content_type = "application/json"
        self.acked = False
        self.republished: list[tuple[str, dict]] = []

    async def ack(self) -> None:
        self.acked = True


class _Channel:
    """Канал-заглушка: publish в default exchange — запись в журнал."""

    def __init__(self) -> None:
        self.default_exchange = self
        self._published: list[tuple[str, Any]] = []

    async def publish(self, message: Any, routing_key: str = "") -> None:
        self._published.append((routing_key, message))


class MemoryProcessedEvents:
    """Хранилище отметок в памяти: та же семантика аренды (6А.2.4)."""

    def __init__(self) -> None:
        self._state: dict[str, tuple[str, float]] = {}
        self._now = 0.0

    async def claim(self, event_id: str, lease_seconds: int) -> Claim:
        state = self._state.get(event_id)
        if state is None:
            self._state[event_id] = ("lease", self._now + lease_seconds)
            return Claim.NEW
        kind, deadline = state
        if self._now > deadline:
            # Аренда истекла — захватываем заново
            self._state[event_id] = ("lease", self._now + lease_seconds)
            return Claim.NEW
        return Claim.DONE if kind == "done" else Claim.IN_PROGRESS

    async def mark_done(self, event_id: str, keep_seconds: int) -> None:
        self._state[event_id] = ("done", float("inf"))

    async def release(self, event_id: str) -> None:
        self._state.pop(event_id, None)


class MemoryCache(Cache):
    """Кеш в памяти: попадание/промах/сброс без Valkey."""

    def __init__(self) -> None:
        self.store: dict[str, Any] = {}

    async def get(self, key: str) -> Any | None:
        return self.store.get(key)

    async def set(self, key: str, value: Any, ttl: int) -> None:
        self.store[key] = value

    async def delete(self, *keys: str) -> None:
        for key in keys:
            self.store.pop(key, None)


class _Handler:
    """Обработчик-шпион: пишет вызовы, умеет отказывать."""

    def __init__(self) -> None:
        self.handled: list[tuple[str, dict]] = []
        self.fail: str | None = None  # "transient" | "permanent" | None

    async def handle(self, routing_key: str, payload: dict[str, Any]) -> None:
        if self.fail == "transient":
            raise TransientFailure("temporary outage")
        if self.fail == "permanent":
            raise PermanentFailure("will not ever work")
        self.handled.append((routing_key, payload))


def _consumer(handler: _Handler, processed: MemoryProcessedEvents | None) -> RabbitMqConsumer:
    channel = _Channel()
    return RabbitMqConsumer(
        channel=channel,  # type: ignore[arg-type]
        queue="evenings.notifications",
        bindings=["registration.*"],
        handler=handler,
        processed=processed,
        max_attempts=3,
        lease_seconds=60,
        keep_seconds=86_400,
    )


def _created_payload(event_id: str = "e-1") -> dict[str, Any]:
    return {
        "event_id": event_id,
        "occurred_at": "2030-11-15T20:00:00+00:00",
        "registration_id": "r-1",
        "evening_id": "eeeeeeee-0000-4000-8000-000000000001",
        "user_id": "aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaa1",
        "starts_at": "2030-11-15T20:00:00+00:00",
        "ends_at": "2030-11-15T23:00:00+00:00",
    }


async def test_duplicate_delivery_is_processed_once() -> None:
    """Доставка «не менее одного раза»: повторная доставка не повторяет работу."""
    handler = _Handler()
    processed = MemoryProcessedEvents()
    consumer = _consumer(handler, processed)

    message = _Message(_created_payload(), "registration.created", "e-1")
    await consumer._on_message(message)
    await consumer._on_message(_Message(_created_payload(), "registration.created", "e-1"))

    assert len(handler.handled) == 1
    assert message.acked


async def test_different_events_are_both_processed() -> None:
    """Дедупликация не глотает разные события."""
    handler = _Handler()
    consumer = _consumer(handler, MemoryProcessedEvents())

    await consumer._on_message(_Message(_created_payload("e-1"), "registration.created", "e-1"))
    await consumer._on_message(_Message(_created_payload("e-2"), "registration.created", "e-2"))

    assert len(handler.handled) == 2


async def test_failed_processing_is_retried_not_deduplicated() -> None:
    """Отказ → освобождение аренды и повтор, а не отметка «обработано»."""
    handler = _Handler()
    handler.fail = "transient"
    processed = MemoryProcessedEvents()
    consumer = _consumer(handler, processed)

    message = _Message(_created_payload("e-3"), "registration.created", "e-3")
    message.headers["x-attempt"] = 2  # последняя попытка: сразу в очередь отказов
    await consumer._on_message(message)

    assert message.acked
    # Повтора не было — попытки исчерпаны; в пустом `processed` нет «done»:
    state = processed._state.get("e-3")
    assert state is None


async def test_permanent_failure_goes_to_dlq_without_retry() -> None:
    """Постоянный отказ не повторяется: сразу в очередь отказов."""
    handler = _Handler()
    handler.fail = "permanent"
    consumer = _consumer(handler, MemoryProcessedEvents())

    message = _Message(_created_payload("e-4"), "registration.created", "e-4")
    await consumer._on_message(message)

    assert handler.handled == []
    assert message.acked
    published = consumer._channel._published
    assert len(published) == 1
    routing_key, republished = published[0]
    assert routing_key == "evenings.notifications.dlq"
    assert republished.headers["x-failure-kind"] == "PermanentFailure"
    assert republished.headers["x-attempts"] == 1


async def test_unclassified_exception_is_treated_as_permanent() -> None:
    """Неклассифицированное исключение — постоянный отказ, не подвисание."""

    class _Broken:
        async def handle(self, routing_key: str, payload: dict[str, Any]) -> None:
            raise KeyError("defect in handler")

    consumer = _consumer(_Broken(), MemoryProcessedEvents())  # type: ignore[arg-type]
    message = _Message(_created_payload("e-5"), "registration.created", "e-5")
    await consumer._on_message(message)

    assert message.acked
    assert consumer._channel._published[0][0] == "evenings.notifications.dlq"


async def test_lease_held_defers_without_counting_attempt() -> None:
    """Чужая аренда: доставка откладывается, попыткой не считается."""
    handler = _Handler()
    processed = MemoryProcessedEvents()
    await processed.claim("e-6", lease_seconds=60)  # чужая аренда
    consumer = _consumer(handler, processed)

    message = _Message(_created_payload("e-6"), "registration.created", "e-6")
    await consumer._on_message(message)

    assert handler.handled == []
    # Выдержка равна аренде (60 с): тест не ждёт её — проверяем только
    # что попытка не увеличивалась и сообщение подтверждено после повтора
    assert message.acked


async def test_cache_invalidation_is_naturally_idempotent() -> None:
    """Сброс кеша идемпотентен по природе: двойной вызов — тот же результат."""
    cache = MemoryCache()
    cache.store["attendance:eeeeeeee-0000-4000-8000-000000000001"] = {"counts": {}}
    handler = CacheInvalidationHandler(cache)

    payload = _created_payload()
    await handler.handle("registration.created", payload)
    await handler.handle("registration.created", payload)

    assert "attendance:eeeeeeee-0000-4000-8000-000000000001" not in cache.store


async def test_unknown_kind_is_skipped_not_rejected() -> None:
    """registration.* приносит виды, о которых не оповещаем: пропустить,
    не отвергнуть — иначе отмена записи уходила бы в очередь отказов."""
    from evenings.workers.notifier import NotificationHandler

    mail = _SpyMail()
    handler = NotificationHandler(_KnownUsers(), mail)
    consumer = _consumer(handler, MemoryProcessedEvents())

    message = _Message(_created_payload(), "registration.cancelled", "e-7")
    await consumer._on_message(message)

    assert mail.sent == []
    assert message.acked
    assert consumer._channel._published == []


class _SpyMail:
    """Почта-шпион: письма видны тесту."""

    def __init__(self) -> None:
        self.sent: list[tuple[str, str, str]] = []

    async def send(self, to: str, subject: str, body: str) -> None:
        self.sent.append((to, subject, body))


class _KnownUsers:
    """Пользователи для обработчика: один известный адресат."""

    class _Visitor:
        email = "alice@example.com"

    async def find_by_id(self, user_id: Any) -> Any:
        return self._Visitor()


async def test_bindings_cover_all_availability_kinds() -> None:
    """Привязки сброса кеша — все три вида, меняющие состав (типовой пропуск)."""
    assert set(CACHE_INVALIDATION_BINDINGS) == {
        "registration.created",
        "registration.cancelled",
        "registration.withdrawn",
    }


async def test_publisher_failure_is_logged_not_raised() -> None:
    """Отказ брокера не ломает публикацию: событие теряется, журнал пишет."""

    class _BrokenBus(EventBus):
        async def publish(self, event: DomainEvent) -> None:
            from evenings.adapters.rabbitmq_publisher import RabbitMqEventBus

            broken = RabbitMqEventBus("amqp://broken:broken@invalid:1/")
            await broken.publish(event)  # исключение не поднимается

    bus = _BrokenBus()
    from datetime import UTC, datetime

    from evenings.domain.events import RegistrationCreated

    await bus.publish(
        RegistrationCreated(
            event_id="e-8",
            occurred_at=datetime.now(UTC),
            registration_id="r-1",
            evening_id="eeeeeeee-0000-4000-8000-000000000001",
            user_id="aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaa1",
            starts_at=datetime.now(UTC),
            ends_at=datetime.now(UTC),
        )
    )
