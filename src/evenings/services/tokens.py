"""ЛР 4Б: проверка подлинности и выдача маркеров (ADR-0004).

Одна стоимость и одно сообщение для «пользователя нет» и «пароль неверен».
Маркеры — PyJWT HS256; вид маркера (typ) обязателен: обновляющий маркер
не принимается как маркер доступа.
"""

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import jwt

from evenings.domain.errors import InvalidCredentials
from evenings.domain.models import Role, UserId


@dataclass(frozen=True)
class TokenPair:
    """Пара маркеров и срок маркера доступа в секундах."""

    access_token: str
    refresh_token: str
    expires_in: int


@dataclass(frozen=True)
class CurrentUser:
    """Установленная подлинность: кто и с какой ролью."""

    id: UserId
    role: Role


_ACCESS_TTL = timedelta(minutes=15)
_REFRESH_TTL = timedelta(days=7)
_ALGORITHM = "HS256"


def issue_tokens(user_id: UserId, role: Role, secret: str) -> TokenPair:
    """Выдать пару маркеров: доступ 15 минут, обновление 7 дней."""
    now = datetime.now(UTC)
    return TokenPair(
        access_token=_encode(user_id, role, "access", now, _ACCESS_TTL, secret),
        refresh_token=_encode(user_id, role, "refresh", now, _REFRESH_TTL, secret),
        expires_in=int(_ACCESS_TTL.total_seconds()),
    )


def _encode(
    user_id: UserId, role: Role, kind: str, now: datetime, ttl: timedelta, secret: str
) -> str:
    return jwt.encode(
        {
            "sub": str(user_id),
            "role": role.value,
            "typ": kind,  # обязательно: иначе refresh сойдёт за access
            "iat": int(now.timestamp()),
            "exp": int((now + ttl).timestamp()),
            "jti": str(uuid4()),  # id маркера; отзыв не реализован (ADR-0004)
        },
        secret,
        algorithm=_ALGORITHM,
    )


def decode_token(token: str, expected_typ: str, secret: str) -> CurrentUser:
    """Разобрать маркер; неверные подпись, срок или вид — InvalidCredentials."""
    try:
        payload = jwt.decode(token, secret, algorithms=[_ALGORITHM])
    except jwt.PyJWTError as error:
        raise InvalidCredentials("маркер недействителен") from error
    if payload.get("typ") != expected_typ:
        raise InvalidCredentials("вид маркера не подходит операции")
    return CurrentUser(
        id=UserId(payload["sub"]),
        role=Role(payload["role"]),
    )
