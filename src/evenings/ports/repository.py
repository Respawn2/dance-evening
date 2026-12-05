"""What the service needs from storage. Declared by the consumer.

Агрегаты «Вечер» и «Запись» разделены (ЛР 2Б), поэтому порта два;
в каждом — только методы, нужные текущему сценарию (разделение интерфейсов).

Методы асинхронные с ЛР 4А: драйвер базы — asyncpg, и синхронный порт
принудил бы к мостам с потоками. Обращение к внешнему ресурсу — то место,
которое ждёт, а не вычисляет.
"""

from typing import Protocol

from evenings.domain.models import Evening, EveningId, Registration, UserId


class EveningRepository(Protocol):
    async def get(self, evening_id: EveningId) -> Evening | None: ...


class RegistrationRepository(Protocol):
    async def add(self, registration: Registration) -> None: ...

    async def find_active(self, evening_id: EveningId, user_id: UserId) -> Registration | None: ...

    async def count_active(self, evening_id: EveningId) -> int: ...
