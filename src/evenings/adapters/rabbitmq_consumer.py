"""Потребитель с дедупликацией, повторами и очередью отказов (ЛР 6А, шаг 3).

Порядок в _process и есть решение из 6А.2.4: захват аренды →
обработка → «обработано» → подтверждение. Ни одна отметка не говорит
«обработано» раньше, чем обработка удалась.
"""

import asyncio
import json
import random
from datetime import UTC, datetime
from typing import Any, Protocol

import aio_pika
import structlog
from aio_pika.abc import AbstractIncomingMessage
from structlog.typing import FilteringBoundLogger

from evenings.adapters.rabbitmq_publisher import EXCHANGE
from evenings.ports.processed_events import Claim, ProcessedEvents
from evenings.workers.errors import LeaseHeld, PermanentFailure, TransientFailure


class EventHandler(Protocol):
    async def handle(self, routing_key: str, payload: dict[str, Any]) -> None: ...


def next_delay(attempt: int, base: float = 1.0, cap: float = 30.0) -> float:
    """Экспоненциальная выдержка с полным разбросом (6А.2.5).

    Разброс обязателен: сто обработчиков, отказавших одновременно,
    без него повторят одновременно и уронят восстанавливающуюся службу.
    """
    return random.uniform(0, min(cap, base * (2**attempt)))


def _kind(message: AbstractIncomingMessage) -> str:
    """Собственный ключ маршрутизации события. Повторная копия приходит
    в очередь по её имени, поэтому исходный ключ едет с ней в заголовке."""
    header = (message.headers or {}).get("x-original-routing-key")
    return str(header) if header else str(message.routing_key or "")


class RabbitMqConsumer:
    def __init__(
        self,
        channel: aio_pika.abc.AbstractChannel,
        queue: str,
        bindings: list[str],
        handler: EventHandler,
        processed: ProcessedEvents | None,
        max_attempts: int = 3,
        prefetch: int = 10,
        lease_seconds: int = 60,
        keep_seconds: int = 86_400,
    ) -> None:
        self._channel = channel
        self._queue_name, self._dlq_name = queue, f"{queue}.dlq"
        self._bindings = bindings
        self._handler = handler
        self._processed = processed  # None: обработчик идемпотентен по природе
        self._max_attempts = max_attempts
        self._prefetch = prefetch
        self._lease = lease_seconds
        self._keep = keep_seconds

    async def setup(self) -> None:
        # Предел выборки: сколько сообщений держим неподтверждёнными.
        # На перезапуске всё удержанное возвращается на повторную доставку
        await self._channel.set_qos(prefetch_count=self._prefetch)

        dlq = await self._channel.declare_queue(self._dlq_name, durable=True)
        queue = await self._channel.declare_queue(
            self._queue_name,
            durable=True,
            arguments={
                "x-dead-letter-exchange": "",
                "x-dead-letter-routing-key": self._dlq_name,
            },
        )
        exchange = await self._channel.declare_exchange(
            EXCHANGE, aio_pika.ExchangeType.TOPIC, durable=True
        )
        # Очередь своя у каждого потребителя; привязки решают, какие
        # события в неё попадают. Новый вид события не меняет публикацию
        for routing_key in self._bindings:
            await queue.bind(exchange, routing_key=routing_key)
        self._queue, self._dlq = queue, dlq

    async def run_until(self, stop: asyncio.Event) -> None:
        """Потреблять до сигнала остановки, новых сообщений не брать.

        Неподтверждённые сообщения возвращаются в очередь при закрытии
        канала и доставляются повторно.
        """
        consumer_tag = await self._queue.consume(self._on_message)
        await stop.wait()
        await self._queue.cancel(consumer_tag)

    async def _on_message(self, message: AbstractIncomingMessage) -> None:
        log = structlog.get_logger().bind(
            event_id=message.message_id,
            routing_key=_kind(message),
            queue=self._queue_name,
        )
        raw_attempt = (message.headers or {}).get("x-attempt", 0)
        attempt = int(raw_attempt) if isinstance(raw_attempt, int | str) else 0

        # Всё, включая дедупликацию, внутри try: отказ хранилища отметок —
        # такой же временный отказ, как и любой другой
        try:
            await self._process(message, log)
        except TransientFailure as error:
            await self._retry_or_dead_letter(message, attempt, error, log)
        except PermanentFailure as error:
            # Повтор постоянного отказа не поможет — сразу в очередь отказов
            log.error("event_rejected_permanently", error=str(error))
            await self._to_dlq(message, attempt + 1, error)
            await message.ack()
        except Exception as error:
            # Неклассифицированное (KeyError, TypeError…) — дефект обработчика.
            # Без подтверждения сообщение повисает неподтверждённым; с повтором —
            # падает так же: «отравленное сообщение». Считаем постоянным:
            # очередь отказов сохранит его для разбора
            log.exception("event_failed_unexpectedly")
            await self._to_dlq(message, attempt + 1, error)
            await message.ack()
        else:
            await message.ack()

    async def _process(self, message: AbstractIncomingMessage, log: FilteringBoundLogger) -> None:
        event_id = message.message_id
        if not event_id:
            # Издатель всегда его ставит. Без него дедуплицировать нечем:
            # все такие сообщения склеились бы в один ключ processed:None
            raise PermanentFailure("message has no message_id")
        try:
            payload = json.loads(message.body)
        except ValueError as error:  # JSONDecodeError, не-UTF-8
            raise PermanentFailure(f"body is not JSON: {error}") from error

        if self._processed is not None:
            claim = await self._processed.claim(event_id, lease_seconds=self._lease)
            if claim is Claim.DONE:
                log.info("event_already_processed")
                return
            if claim is Claim.IN_PROGRESS:
                # Не дубль для отбрасывания: держатель мог умереть на середине
                raise LeaseHeld("event is held by another delivery")

        try:
            # С запасом меньше аренды: при работающем обработчике она не истекает
            async with asyncio.timeout(self._lease / 2):
                await self._handler.handle(_kind(message), payload)
        except TimeoutError as error:
            await self._release(event_id)
            raise TransientFailure("handler timed out") from error
        except Exception:
            # Обработка не удалась: освободить аренду, иначе повтор будет
            # ждать её истечения, а не выполняться
            await self._release(event_id)
            raise

        if self._processed is not None:
            try:
                await self._processed.mark_done(event_id, keep_seconds=self._keep)
            except TransientFailure as error:
                # Работа сделана, отметки нет. Повтор выполнил бы работу
                # вторично: подтвердить и смириться с редким дублем
                log.warning("dedup_mark_failed", error=str(error))
        log.info("event_processed")

    async def _retry_or_dead_letter(
        self,
        message: AbstractIncomingMessage,
        attempt: int,
        error: TransientFailure,
        log: FilteringBoundLogger,
    ) -> None:
        """Подождать и вернуть копию; или очередь отказов после последней попытки.

        Выдержка выполняется внутри обработки: сообщение остаётся
        неподтверждённым и занимает место предела выборки до её конца.
        """
        if isinstance(error, LeaseHeld):
            # Выждать аренду и взглянуть снова; это не неудачная попытка
            delay, next_attempt = float(self._lease), attempt
        elif attempt + 1 >= self._max_attempts:
            log.error("event_attempts_exhausted", attempts=attempt + 1, error=str(error))
            await self._to_dlq(message, attempt + 1, error)
            await message.ack()
            return
        else:
            delay, next_attempt = next_delay(attempt), attempt + 1

        log.warning("event_retry_scheduled", attempt=next_attempt, delay_s=round(delay, 2))
        await asyncio.sleep(delay)
        await self._republish(message, next_attempt)
        await message.ack()

    async def _republish(self, message: AbstractIncomingMessage, attempt: int) -> None:
        """Вернуть копию в собственную очередь потребителя.

        Через обмен по умолчанию, прямо в очередь по имени. Через
        evenings.events копия дошла бы до всех привязанных очередей,
        и второй потребитель обработал бы событие ещё раз.
        """
        await self._channel.default_exchange.publish(
            aio_pika.Message(
                body=message.body,
                message_id=message.message_id,
                content_type=message.content_type,
                delivery_mode=aio_pika.DeliveryMode.PERSISTENT,
                headers={
                    **(message.headers or {}),
                    "x-attempt": attempt,
                    "x-original-routing-key": _kind(message),
                },
            ),
            routing_key=self._queue_name,
        )

    async def _to_dlq(
        self, message: AbstractIncomingMessage, attempts: int, error: Exception
    ) -> None:
        """В очередь отказов едет всё, что нужно для разбора (шаг 7)."""
        # x-attempt считает попытки в рабочей очереди и не переносится:
        # возвращённое после исправления сообщение начинает с первой попытки
        headers = {k: v for k, v in (message.headers or {}).items() if k != "x-attempt"}
        await self._channel.default_exchange.publish(
            aio_pika.Message(
                body=message.body,  # исходное сообщение целиком
                message_id=message.message_id,
                content_type=message.content_type,
                delivery_mode=aio_pika.DeliveryMode.PERSISTENT,
                headers={
                    **headers,
                    "x-original-routing-key": _kind(message),
                    "x-attempts": attempts,
                    "x-failure-kind": type(error).__name__,
                    "x-failure-reason": str(error)[:500],
                    "x-failed-at": datetime.now(UTC).isoformat(),
                },
            ),
            routing_key=self._dlq_name,
        )

    async def _release(self, event_id: str) -> None:
        if self._processed is None:
            return
        try:
            await self._processed.release(event_id)
        except TransientFailure as error:
            # Аренда истечёт сама; повтор тогда дождётся её
            structlog.get_logger().warning(
                "dedup_release_failed", event_id=event_id, error=str(error)
            )
