"""ЛР 4Б: сценарий входа.

Перебор не должен узнать, какие адреса зарегистрированы: одно сообщение
и одна стоимость для «пользователя нет» и «пароль неверен».
"""

from evenings.domain.errors import InvalidCredentials
from evenings.domain.models import User
from evenings.ports.repository import UsersRepository
from evenings.services.passwords import verify_password


class AuthService:
    """Вход по почте и паролю; маркеры выдаёт services/tokens.py."""

    def __init__(self, users: UsersRepository) -> None:
        self._users = users

    async def authenticate(self, email: str, password: str) -> User:
        """Установить подлинность или отказать одним сообщением на оба случая."""
        user = await self._users.find_by_email(email)
        stored_hash = user.password_hash if user is not None else None
        if user is None or not verify_password(stored_hash, password):
            raise InvalidCredentials("неверная почта или пароль")
        assert user is not None  # для mypy: ветка выше гарантирует
        return user
