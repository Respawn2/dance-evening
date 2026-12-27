"""ЛР 4Б: репозиторий пользователей на PostgreSQL — только чтение для входа."""

import asyncpg

from evenings.domain.models import Role, User, UserId

_SELECT = """
    SELECT id, email, nickname, role, password_hash
      FROM users
     WHERE lower(email) = lower($1)
"""

_SELECT_BY_ID = """
    SELECT id, email, nickname, role, password_hash
      FROM users
     WHERE id = $1
"""


class PostgresUsersRepository:
    """Реализация UsersRepository поверх пула или соединения asyncpg.

    Вход — чтение без транзакции: пул сам выдаёт соединение на запрос
    и возвращает его; держать соединение на каждый вход дорого.
    """

    def __init__(self, pool: asyncpg.Pool) -> None:
        self._pool = pool

    async def find_by_email(self, email: str) -> User | None:
        row = await self._pool.fetchrow(_SELECT, email)
        return _row_to_user(row) if row is not None else None

    async def find_by_id(self, user_id: UserId) -> User | None:
        """Для обработчика оповещений (ЛР 6А): адрес письма по идентификатору."""
        row = await self._pool.fetchrow(_SELECT_BY_ID, user_id)
        return _row_to_user(row) if row is not None else None


def _row_to_user(row: asyncpg.Record) -> User:
    return User(
        id=UserId(str(row["id"])),
        email=row["email"],
        nickname=row["nickname"],
        role=Role(row["role"]),
        password_hash=row["password_hash"],
    )
