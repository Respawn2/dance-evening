"""События предметной области (ЛР 2Б) как код. ЛР 6А, шаг 2.

Идентификатор события порождается публикующим вместе с событием,
а не брокером: издатель, не дождавшийся подтверждения, публикует то же
событие снова; идентификатор от брокера отличался бы — и дедупликация
по нему не сработала бы.
"""

from dataclasses import dataclass
from datetime import datetime
from typing import ClassVar
from uuid import uuid4

from evenings.domain.models import EveningId, RegistrationId, UserId


@dataclass(frozen=True, slots=True)
class DomainEvent:
    """Базовый класс. Вид события — свойство класса, а не поле:

    ClassVar не попадает ни в конструктор, ни в тело сообщения; ключ
    маршрутизации идёт заголовком сообщения, а не в полезной нагрузке.
    """

    routing_key: ClassVar[str]

    event_id: str
    occurred_at: datetime

    @staticmethod
    def new_id() -> str:
        return str(uuid4())


@dataclass(frozen=True, slots=True)
class RegistrationCreated(DomainEvent):
    """Запись создана (FR-04): письмо участнику — задача обработчика."""

    routing_key: ClassVar[str] = "registration.created"

    registration_id: RegistrationId
    evening_id: EveningId
    user_id: UserId
    # Период и вечер едут с событием: сбросу кеша и письму они нужны,
    # получатель не должен ходить за ними в базу
    starts_at: datetime
    ends_at: datetime


@dataclass(frozen=True, slots=True)
class RegistrationCancelled(DomainEvent):
    """Запись отменена самим участником (FR-05). Письмо не нужно:
    участник отменил запись сам, сообщать ему нечего.
    """

    routing_key: ClassVar[str] = "registration.cancelled"

    registration_id: RegistrationId
    evening_id: EveningId
    user_id: UserId
    starts_at: datetime
    ends_at: datetime


@dataclass(frozen=True, slots=True)
class RegistrationWithdrawn(DomainEvent):
    """Запись снята организатором (FR-21): участнику уходит письмо с причиной.

    Отмена и снятие — два вида события, а не одно с признаком: так
    они названы в ЛР 2Б и различаются статусами (cancelled/withdrawn);
    очередь сброса кеша привязывается к каждому по ключу.
    """

    routing_key: ClassVar[str] = "registration.withdrawn"

    registration_id: RegistrationId
    evening_id: EveningId
    user_id: UserId
    starts_at: datetime
    ends_at: datetime
    reason: str  # инвариант И-4: у снятия причина обязательна
    withdrawn_by: UserId  # организатор
