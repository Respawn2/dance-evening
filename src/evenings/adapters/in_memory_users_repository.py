"""ЛР 4Б: пользователи в памяти — дубль для быстрых тестов входа."""

from evenings.domain.models import Role, User, UserId

_TEST_USERS = [
    User(
        id=UserId("u-1"),
        email="alice@example.com",
        nickname="Алиса",
        role=Role.VISITOR,
        password_hash=None,
    ),
    User(
        id=UserId("u-2"),
        email="bob@example.com",
        nickname="Борис",
        role=Role.VISITOR,
        password_hash=None,
    ),
    User(
        id=UserId("u-3"),
        email="olga@example.com",
        nickname="Ольга",
        role=Role.ORGANIZER,
        password_hash=None,
    ),
]


class InMemoryUsersRepository:
    """Хранилище пользователей для быстрых тестов; пароли — ЛР 4Б."""

    def __init__(self) -> None:
        self._users = {u.email: u for u in _TEST_USERS}

    async def find_by_email(self, email: str) -> User | None:
        return self._users.get(email.lower())

    async def find_by_id(self, user_id: UserId) -> User | None:
        """Для обработчика оповещений (ЛР 6А) — в тестовой форме."""
        for user in self._users.values():
            if user.id == user_id:
                return user
        return None
