"""Registration repository on PostgreSQL: SQL by hand.

SQL пишется руками (ADR-0006): хранилище — перевод строк в объекты
и объектов в строки, и он единственный знает имена колонок и ограничения.
Значения передаются подстановкой $1, $2 — склейка строк в запросах запрещена
конвейером; здесь типы проверяет драйвер.

Номера мест назначаются базой (INSERT ... SELECT COALESCE(MAX(place_no), 0) + 1):
состязание двух одновременных запросов на последнее место ловит
registrations_place_unique, а не счётчик в коде (AC-04.3).
"""

import asyncpg

from evenings.domain.errors import AlreadyRegistered, EveningFull
from evenings.domain.models import (
    DanceRole,
    EveningId,
    Registration,
    RegistrationId,
    RegistrationStatus,
    UserId,
)

_ACTIVE = ("active", "confirmed")

_INSERT = """
    INSERT INTO registrations (id, evening_id, user_id, dance_role, status, place_no, created_at)
    SELECT $1, $2, $3, $4, 'active', COALESCE(MAX(place_no), 0) + 1, now()
      FROM registrations
     WHERE evening_id = $2 AND status = ANY($5)
"""

_SELECT_ACTIVE_FOR_EVENING = """
    SELECT id, evening_id, user_id, dance_role, status, created_at, place_no
      FROM registrations
     WHERE evening_id = $1 AND status = ANY($2)
     ORDER BY place_no
"""

# Состав «Кто идёт»: ник из users, роль из записи (FR-06)
_SELECT_ATTENDANCE = """
    SELECT u.nickname, r.dance_role
      FROM registrations r
      JOIN users u ON u.id = r.user_id
     WHERE r.evening_id = $1 AND r.status = ANY($2)
     ORDER BY r.place_no
"""

_FIND_ACTIVE = """
    SELECT id, evening_id, user_id, dance_role, status, created_at, place_no
      FROM registrations
     WHERE evening_id = $1 AND user_id = $2 AND status = ANY($3)
"""

_COUNT_ACTIVE = """
    SELECT count(*)::int
      FROM registrations
     WHERE evening_id = $1 AND status = ANY($2)
"""

_SELECT_ONE = """
    SELECT id, evening_id, user_id, dance_role, status, created_at, place_no
      FROM registrations
     WHERE id = $1
"""

_UPDATE_STATUS = """
    UPDATE registrations SET status = $1 WHERE id = $2
"""

# «Мои записи», свежие сверху (ЛР 8): запрос, для которого в миграции 0004
# создан registrations_user_recent_idx (user_id, created_at DESC)
_SELECT_FOR_USER = """
    SELECT id, evening_id, user_id, dance_role, status, created_at, place_no
      FROM registrations
     WHERE user_id = $1
     ORDER BY created_at DESC, place_no DESC
"""


def _row_to_registration(row: asyncpg.Record) -> Registration:
    return Registration(
        id=RegistrationId(str(row["id"])),
        evening_id=EveningId(str(row["evening_id"])),
        user_id=UserId(str(row["user_id"])),
        dance_role=DanceRole(row["dance_role"]),
        status=RegistrationStatus(row["status"]),
        created_at=row["created_at"],
        place_no=int(row["place_no"]),
    )


class PostgresRegistrationRepository:
    """Реализация RegistrationRepository поверх соединения asyncpg."""

    def __init__(self, connection: asyncpg.pool.PoolConnectionProxy) -> None:
        self._connection = connection

    async def add(self, registration: Registration) -> None:
        """Вставка с назначением номера места базой.

        Нарушения ловятся по имени ограничения: registrations_active_unique —
        «уже записан» (AC-04.4), registrations_place_unique — «место занято»
        при гонке за последнее место (AC-04.3).
        """
        try:
            await self._connection.execute(
                _INSERT,
                registration.id,
                registration.evening_id,
                registration.user_id,
                registration.dance_role.value,
                _ACTIVE,
            )
        except asyncpg.UniqueViolationError as violation:
            if violation.constraint_name == "registrations_active_unique":
                raise AlreadyRegistered(
                    f"user {registration.user_id} already registered"
                ) from violation
            if violation.constraint_name == "registrations_place_unique":
                raise EveningFull("the last place was taken concurrently") from violation
            raise

    async def get(self, registration_id: RegistrationId) -> Registration | None:
        row = await self._connection.fetchrow(_SELECT_ONE, registration_id)
        return _row_to_registration(row) if row is not None else None

    async def update(self, registration: Registration) -> None:
        await self._connection.execute(_UPDATE_STATUS, str(registration.status), registration.id)

    async def attendance(self, evening_id: EveningId) -> list[tuple[str, str]]:
        """Состав «Кто идёт»: ники с ролями; ники — публичная информация (К-2)."""
        rows = await self._connection.fetch(_SELECT_ATTENDANCE, evening_id, _ACTIVE)
        return [(row["nickname"], row["dance_role"]) for row in rows]

    async def list_active(self, evening_id: EveningId) -> list[Registration]:
        rows = await self._connection.fetch(_SELECT_ACTIVE_FOR_EVENING, evening_id, _ACTIVE)
        return [_row_to_registration(row) for row in rows]

    async def find_active(self, evening_id: EveningId, user_id: UserId) -> Registration | None:
        row = await self._connection.fetchrow(_FIND_ACTIVE, evening_id, user_id, _ACTIVE)
        return _row_to_registration(row) if row is not None else None

    async def count_active(self, evening_id: EveningId) -> int:
        counted = await self._connection.fetchval(_COUNT_ACTIVE, evening_id, _ACTIVE)
        return int(counted)

    async def list_by_user(self, user_id: UserId) -> list[Registration]:
        rows = await self._connection.fetch(_SELECT_FOR_USER, user_id)
        return [_row_to_registration(row) for row in rows]
