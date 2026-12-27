"""What the service needs from storage. Declared by the consumer.

Агрегаты «Вечер» и «Запись» разделены (ЛР 2Б), поэтому порта два;
в каждом — только методы, нужные текущему сценарию (разделение интерфейсов).

Методы асинхронные с ЛР 4А: драйвер базы — asyncpg, и синхронный порт
принудил бы к мостам с потоками. Обращение к внешнему ресурсу — то место,
которое ждёт, а не вычисляет.
"""

from typing import Protocol

from evenings.domain.models import (
    Evening,
    EveningId,
    Registration,
    RegistrationId,
    User,
    UserId,
)


class EveningRepository(Protocol):
    async def get(self, evening_id: EveningId) -> Evening | None: ...

    async def add(self, evening: Evening) -> None: ...

    async def list_announced(self, category: str | None) -> list[Evening]: ...


class RegistrationRepository(Protocol):
    async def add(self, registration: Registration) -> None: ...

    async def get(self, registration_id: RegistrationId) -> Registration | None: ...

    async def update(self, registration: Registration) -> None: ...

    async def list_active(self, evening_id: EveningId) -> list[Registration]: ...

    async def attendance(self, evening_id: EveningId) -> list[tuple[str, str]]: ...

    async def find_active(self, evening_id: EveningId, user_id: UserId) -> Registration | None: ...

    async def count_active(self, evening_id: EveningId) -> int: ...

    async def list_by_user(self, user_id: UserId) -> list[Registration]:
        """Все записи пользователя, свежие сверху — «Мои записи» (ЛР 8).

        Запрос потребителя: до появления клиента операции не было, хотя
        индекс registrations_user_recent_idx (миграция 0004) ждал её.
        """
        ...


class UsersRepository(Protocol):
    """Чтение пользователей для входа (ЛР 4Б); запись — только сидами."""

    async def find_by_email(self, email: str) -> User | None: ...

    async def find_by_id(self, user_id: UserId) -> User | None:
        """Для обработчика оповещений (ЛР 6А): адрес по идентификатору."""
        ...
