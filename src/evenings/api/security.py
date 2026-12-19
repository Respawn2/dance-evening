"""ЛР 4Б: проверка маркера и прав — защищённость по умолчанию.

Подлинность отвечает «кто», права — «может ли»: две разные проверки.
Маркер вида refresh не принимается как access — проверка поля typ.
"""

from typing import Annotated

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from evenings.config import Settings, get_settings
from evenings.domain.errors import DomainError
from evenings.domain.models import Role, UserId
from evenings.services.tokens import CurrentUser, decode_token

_bearer = HTTPBearer(auto_error=False)


class _NoToken(DomainError):
    """Маркер не передан: 401, а не 403 — подлинность не установлена."""


class _Forbidden(DomainError):
    """Подлинность установлена, прав недостаточно: 403."""


async def require_user(
    request: Request,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> CurrentUser:
    """Установить подлинность по маркеру доступа."""
    if credentials is None:
        raise _NoToken("маркер доступа не передан")
    return decode_token(credentials.credentials, "access", settings.jwt_secret.get_secret_value())


async def require_organizer(
    user: Annotated[CurrentUser, Depends(require_user)],
) -> CurrentUser:
    """Право организатора; посетителю — 403."""
    if user.role is not Role.ORGANIZER:
        raise _Forbidden("операция доступна организатору")
    return user


def current_user_id(user: Annotated[CurrentUser, Depends(require_user)]) -> UserId:
    """Идентификатор из маркера — источник владельца, тело его не задаёт."""
    return user.id


# Соответствие внутренних ошибок кодам состояния — таблица errors.py;
# HTTPException здесь не используется: единый формат на весь API.
_HTTP_STATUS = {_NoToken: 401, _Forbidden: 403}


def register_security_statuses() -> None:
    """Пусто: статусы 401/403 назначаются таблицей в errors.py.

    Функция оставлена как точка расширения: ошибки подлинности и прав
    объявлены здесь, а коды им назначает один обработчик DomainError.
    """
    return None
