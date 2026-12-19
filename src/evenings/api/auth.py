"""ЛР 4Б: выдача и обновление маркеров.

Предел частоты на выдачу — защита от подбора: 5 попыток в минуту
с одного адреса. Полное ограничение частоты (разделяемое) — ЛР 7.
"""

from typing import Annotated

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, EmailStr, Field

from evenings.config import Settings, get_settings
from evenings.domain.errors import InvalidCredentials
from evenings.services.auth_service import AuthService
from evenings.services.rate_limiter import RateLimiter
from evenings.services.tokens import CurrentUser, TokenPair, issue_tokens

router = APIRouter(tags=["auth"])

_ATTEMPTS = 5
_WINDOW_SECONDS = 60


class Credentials(BaseModel):
    """Почта и пароль; в журнал и ответы не попадают."""

    email: EmailStr = Field(max_length=320)
    password: str = Field(min_length=8, max_length=128)


class RefreshRequest(BaseModel):
    """Обновляющий маркер меняется на новую пару."""

    refresh_token: str = Field(min_length=20)


def get_auth_service(request: Request) -> AuthService:
    """Сценарий входа на репозитории пользователей хранилища.

    PostgreSQL: вход — чтение, транзакция не нужна, но соединение берётся
    из того же хранилища, чтобы не открывать второе на каждый вход.
    """
    store = request.app.state.auth_store
    return AuthService(store.users_repository)


def get_rate_limiter(request: Request) -> RateLimiter:
    """Один лимитер на процесс (app.state)."""
    limiter: RateLimiter | None = getattr(request.app.state, "rate_limiter", None)
    if limiter is None:
        limiter = RateLimiter()
        request.app.state.rate_limiter = limiter
    return limiter


@router.post(
    "/v1/auth/token",
    response_model=TokenPair,
    summary="Получить маркеры по почте и паролю",
)
async def issue_tokens_handler(
    request: Request,
    payload: Credentials,
    limiter: Annotated[RateLimiter, Depends(get_rate_limiter)],
    service: Annotated[AuthService, Depends(get_auth_service)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> dict[str, object]:
    """Вход; одно сообщение на оба случая отказа (перебор не узнает адреса)."""
    client_host = request.client.host if request.client else "unknown"
    limiter.check(f"auth:{client_host}", _ATTEMPTS, _WINDOW_SECONDS)
    user = await service.authenticate(payload.email, payload.password)
    pair = issue_tokens(user.id, user.role, settings.jwt_secret.get_secret_value())
    return {
        "access_token": pair.access_token,
        "refresh_token": pair.refresh_token,
        "expires_in": pair.expires_in,
    }


@router.post(
    "/v1/auth/refresh",
    response_model=TokenPair,
    summary="Обновить маркер доступа",
)
async def refresh_tokens_handler(
    payload: RefreshRequest,
    settings: Annotated[Settings, Depends(get_settings)],
) -> dict[str, object]:
    """Обновляющий маркер — новая пара; access здесь не принимается (typ)."""
    user = _decode_refresh(payload.refresh_token, settings)
    pair = issue_tokens(user.id, user.role, settings.jwt_secret.get_secret_value())
    return {
        "access_token": pair.access_token,
        "refresh_token": pair.refresh_token,
        "expires_in": pair.expires_in,
    }


def _decode_refresh(token: str, settings: Settings) -> CurrentUser:
    from evenings.services.tokens import decode_token

    try:
        return decode_token(token, "refresh", settings.jwt_secret.get_secret_value())
    except InvalidCredentials:
        raise InvalidCredentials("обновляющий маркер недействителен") from None
