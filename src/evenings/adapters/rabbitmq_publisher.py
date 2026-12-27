"""Публикация с подтверждениями (ЛР 6А, шаг 3).

Все три настройки долговечности обязательны: долговечная очередь,
устойчивые сообщения, подтверждение публикации. Подключение откладывается
до первой публикации: api обязан подниматься и работать без брокера
(несущественная зависимость, 6А.2.7).
"""

import asyncio
import json
from dataclasses import asdict
from datetime import datetime
from typing import Any

import aio_pika
import structlog

from evenings.domain.events import DomainEvent

EXCHANGE = "evenings.events"


def _to_payload(event: DomainEvent) -> dict[str, Any]:
    """Поля события как значения JSON. routing_key — ClassVar, не поле:
    едет ключом маршрутизации сообщения, а не в теле."""
    return {
        name: value.isoformat() if isinstance(value, datetime) else value
        for name, value in asdict(event).items()
    }


def _to_message(event: DomainEvent) -> aio_pika.Message:
    return aio_pika.Message(
        body=json.dumps(_to_payload(event)).encode(),
        content_type="application/json",
        message_id=event.event_id,
        delivery_mode=aio_pika.DeliveryMode.PERSISTENT,  # 2 из 3 настроек
        headers={"event_type": type(event).__name__},
    )


class RabbitMqEventBus:
    """Подключается при первом использовании: api стартует и без брокера."""

    def __init__(self, url: str) -> None:
        self._url = url
        self._connection: aio_pika.abc.AbstractRobustConnection | None = None
        self._exchange: aio_pika.abc.AbstractExchange | None = None

    async def close(self) -> None:
        """Вызывается при остановке: lifespan у api, finally у обработчика."""
        if self._connection is not None:
            await self._connection.close()

    async def publish(self, event: DomainEvent) -> None:
        try:
            # Мёртвый брокер не должен подвешивать запрос
            async with asyncio.timeout(2):
                exchange = await self._ensure_exchange()
                # Третья настройка: публикация с подтверждением. Без него
                # publish() возвращается раньше, чем брокер принял сообщение
                await exchange.publish(_to_message(event), routing_key=event.routing_key)
        except (aio_pika.exceptions.AMQPError, ConnectionError, TimeoutError) as error:
            # Брокер — несущественная зависимость: запись важнее оповещения.
            # Событие теряется; известное ограничение — async-decisions.md
            structlog.get_logger().error(
                "event_publish_failed", event_id=event.event_id, error=str(error)
            )
            return
        structlog.get_logger().info(
            "event_published", event_id=event.event_id, routing_key=event.routing_key
        )

    async def _ensure_exchange(self) -> aio_pika.abc.AbstractExchange:
        if self._exchange is None:
            self._connection = await aio_pika.connect_robust(self._url)
            channel = await self._connection.channel()  # подтверждения включены по умолчанию
            self._exchange = await channel.declare_exchange(
                EXCHANGE, aio_pika.ExchangeType.TOPIC, durable=True
            )
        return self._exchange
