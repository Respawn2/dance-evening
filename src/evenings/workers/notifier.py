"""Обработчик оповещений и точка входа worker (ЛР 6А, шаги 3 и 7).

Очередь оповещений привязана к registration.*: в неё приходят все виды
событий записи, включая будущие. Письмо отправляется по двум видам:
registration.created — подтверждение, registration.withdrawn — участнику
о снятии с причиной. Отмена участником пропускается: он отменил запись
сам, сообщать ему нечего.
"""

import asyncio
import signal
from datetime import datetime
from typing import Any, ClassVar, Protocol

import aio_pika
import structlog
from pydantic import BaseModel, ValidationError
from redis.asyncio import Redis

from evenings.adapters.pool import create_pool
from evenings.adapters.rabbitmq_consumer import RabbitMqConsumer
from evenings.adapters.smtp_mail import SmtpMail
from evenings.adapters.valkey_cache import ValkeyCache
from evenings.adapters.valkey_processed_events import ValkeyProcessedEvents
from evenings.config import get_settings
from evenings.domain.models import UserId
from evenings.logging import configure_logging
from evenings.workers.cache_invalidator import (
    CACHE_INVALIDATION_BINDINGS,
    CacheInvalidationHandler,
)
from evenings.workers.errors import PermanentFailure, TransientFailure


class RegistrationCreatedPayload(BaseModel):
    registration_id: str
    evening_id: str
    user_id: str
    starts_at: datetime
    ends_at: datetime


class RegistrationWithdrawnPayload(RegistrationCreatedPayload):
    reason: str
    withdrawn_by: str


class Visitors(Protocol):
    """Единственный метод, нужный обработчику от репозитория пользователей."""

    async def find_by_id(self, visitor_id: UserId) -> Any | None: ...


class Mail(Protocol):
    async def send(self, to: str, subject: str, body: str) -> None: ...


class NotificationHandler:
    """Письма по видам событий, о которых оповещаем. Прочие виды
    пропускаются с записью в журнал, не отвергаются: очередь привязана
    к registration.*, и новые виды приходят сюда же.
    """

    _PAYLOADS: ClassVar[dict[str, type[RegistrationCreatedPayload]]] = {
        "registration.created": RegistrationCreatedPayload,
        "registration.withdrawn": RegistrationWithdrawnPayload,
        # registration.cancelled отсутствует намеренно:
        # участник отменил запись сам
    }

    def __init__(self, visitors: Visitors, mail: Mail) -> None:
        self._visitors = visitors
        self._mail = mail

    async def handle(self, routing_key: str, payload: dict[str, Any]) -> None:
        model = self._PAYLOADS.get(routing_key)
        if model is None:
            # Вид, о котором этот обработчик не оповещает: не отказ
            structlog.get_logger().info("event_kind_not_notified", routing_key=routing_key)
            return

        try:
            event = model.model_validate(payload)
        except ValidationError as error:
            # Битая полезная нагрузка известного вида: повтор не изменит её
            raise PermanentFailure(f"malformed payload: {error}") from error

        visitor = await self._visitors.find_by_id(UserId(event.user_id))
        if visitor is None:
            raise PermanentFailure(f"unknown visitor {event.user_id}")

        try:
            await self._mail.send(visitor.email, _subject(event), _body(event))
        except OSError as error:
            # Отказ соединения, таймаут, неизвестный хост, ошибки SMTP —
            # всё подклассы OSError. Неперехваченный отказ почты дошёл бы
            # до общей ветки потребителя и ушёл в очередь отказов как
            # дефект кода, хотя это временный сбой среды
            raise TransientFailure(f"mail server unavailable: {error}") from error


def _subject(event: RegistrationCreatedPayload) -> str:
    if isinstance(event, RegistrationWithdrawnPayload):
        return "Запись снята"
    return "Запись подтверждена"


def _body(event: RegistrationCreatedPayload) -> str:
    period = f"вечер {event.evening_id}, {event.starts_at:%d.%m.%Y %H:%M}–{event.ends_at:%H:%M}"
    if isinstance(event, RegistrationWithdrawnPayload):
        return f"Организатор снял вашу запись ({period}). Причина: {event.reason}."
    return f"Вы записались: {period}."


async def main() -> None:
    """Два потребителя в одном процессе: оповещения и сброс кеша.

    Каждому — свой канал: очередь и предел выборки у потребителя свои.
    """
    settings = get_settings()
    configure_logging(settings.log_level, settings.environment)

    broker = await aio_pika.connect_robust(str(settings.broker_url))
    valkey = Redis.from_url(str(settings.cache_url))
    users_pool = await create_pool(str(settings.database_url))
    from evenings.adapters.postgres_users_repository import PostgresUsersRepository

    users = PostgresUsersRepository(users_pool)
    processed = ValkeyProcessedEvents(valkey)

    notifier = RabbitMqConsumer(
        channel=await broker.channel(),
        queue="evenings.notifications",
        bindings=["registration.*"],
        handler=NotificationHandler(users, SmtpMail(settings.smtp_host, settings.smtp_port)),
        processed=processed,  # письмо не идемпотентно: дедупликация нужна
        max_attempts=settings.notification_max_attempts,
        lease_seconds=settings.processing_lease_seconds,
        keep_seconds=settings.processed_events_ttl_hours * 3600,
    )
    invalidator = RabbitMqConsumer(
        channel=await broker.channel(),
        queue="evenings.cache-invalidation",
        bindings=CACHE_INVALIDATION_BINDINGS,
        handler=CacheInvalidationHandler(ValkeyCache(valkey)),
        processed=None,  # удаление ключа идемпотентно по природе
    )
    await notifier.setup()
    await invalidator.setup()

    stop = asyncio.Event()
    loop = asyncio.get_running_loop()
    for signal_name in (signal.SIGTERM, signal.SIGINT):
        loop.add_signal_handler(signal_name, stop.set)
    structlog.get_logger().info("worker_started", queues=["notifications", "cache-invalidation"])
    try:
        await asyncio.gather(notifier.run_until(stop), invalidator.run_until(stop))
    finally:
        await users_pool.close()
        await valkey.aclose()
        await broker.close()


if __name__ == "__main__":
    asyncio.run(main())
