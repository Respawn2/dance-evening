"""ЛР 4Б, шаг 3: единый формат ошибки — RFC 9457 + request_id.

Таблица соответствия ошибки коду — одна на весь API (слой доставки);
обработчики не выбирают коды состояния. В ответе 500 нет подробностей:
они уходят в журнал, связь — через request_id.
"""

import json
from collections.abc import Mapping

import structlog
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from evenings.api.middleware import REQUEST_ID_HEADER
from evenings.api.security import _Forbidden, _NoToken
from evenings.domain.errors import (
    AlreadyRegistered,
    CancellationReasonRequired,
    DomainError,
    EveningAlreadyStarted,
    EveningFull,
    EveningNotFound,
    IdempotencyKeyReused,
    InvalidCredentials,
    InvalidDanceRole,
    InvalidEvening,
    OrganizerOverlap,
    RateLimitExceeded,
    RegistrationNotActive,
    RegistrationNotFound,
)

PROBLEM_BASE = "https://api.evenings.example/problems"
MEDIA_TYPE = "application/problem+json"

_BY_ERROR: dict[type[DomainError], tuple[int, str, str]] = {
    InvalidCredentials: (401, "unauthorized", "Требуется маркер доступа"),
    RateLimitExceeded: (429, "rate-limit-exceeded", "Слишком много попыток"),
    EveningNotFound: (404, "evening-not-found", "Вечер не найден"),
    RegistrationNotFound: (404, "registration-not-found", "Запись не найдена"),
    EveningAlreadyStarted: (409, "evening-already-started", "Вечер уже начался"),
    AlreadyRegistered: (409, "already-registered", "Уже есть активная запись"),
    EveningFull: (409, "evening-full", "Мест нет"),
    RegistrationNotActive: (409, "registration-not-active", "Запись уже прекращена"),
    InvalidEvening: (422, "invalid-evening", "Вечер некорректен"),
    InvalidDanceRole: (422, "invalid-dance-role", "Роль в паре не подходит вечеру"),
    CancellationReasonRequired: (422, "cancellation-reason-required", "Причина снятия обязательна"),
    IdempotencyKeyReused: (422, "idempotency-key-reused", "Ключ уже использован с другим телом"),
    OrganizerOverlap: (409, "organizer-overlap", "Вечера организатора пересекаются"),
    _NoToken: (401, "unauthorized", "Требуется маркер доступа"),
    _Forbidden: (403, "forbidden", "Недостаточно прав"),
}


def problem(
    request: Request,
    status: int,
    slug: str,
    title: str,
    detail: str | None = None,
    *,
    headers: Mapping[str, str] | None = None,
    **extra: object,
) -> JSONResponse:
    """Собрать ответ-проблему; поле errors передаётся через extra."""
    body: dict[str, object] = {
        "type": f"{PROBLEM_BASE}/{slug}",
        "title": title,
        "status": status,
        "instance": request.url.path,
        "request_id": request.state.request_id
        if hasattr(request.state, "request_id")
        else request.headers.get(REQUEST_ID_HEADER, ""),
    }
    if detail:
        body["detail"] = detail
    body.update(extra)
    return JSONResponse(
        status_code=status,
        content=body,
        media_type=MEDIA_TYPE,
        headers=headers,
    )


def register_error_handlers(app: FastAPI) -> None:
    """Зарегистрировать обработчики единого формата на приложении."""

    @app.exception_handler(StarletteHTTPException)
    async def _http(request: Request, error: StarletteHTTPException) -> JSONResponse:
        if error.status_code == 400:
            return problem(
                request,
                400,
                "bad-request",
                "Тело запроса не разобрано",
                detail="Ожидался корректный JSON",
            )
        if error.status_code == 405:
            return problem(
                request,
                405,
                "method-not-allowed",
                "Метод не поддерживается",
                headers=error.headers or {},
            )
        return problem(
            request,
            error.status_code,
            "http-error",
            str(error.detail),
        )

    @app.exception_handler(DomainError)
    async def _domain(request: Request, error: DomainError) -> JSONResponse:
        status, slug, title = _BY_ERROR.get(type(error), (422, "domain-error", "Нарушено правило"))
        detail = str(error)
        extra: dict[str, object] = {}
        if isinstance(error, RateLimitExceeded):
            extra["retry_after"] = _retry_after(error)
        return problem(request, status, slug, title, detail, **extra)  # type: ignore[arg-type]

    @app.exception_handler(json.JSONDecodeError)
    async def _json_decode(request: Request, error: json.JSONDecodeError) -> JSONResponse:
        """Тело не в JSON — 400 в едином формате, не в дефолтном text/plain."""
        return problem(
            request,
            400,
            "bad-request",
            "Тело запроса не разобрано",
            detail="Ожидался корректный JSON",
        )

    @app.exception_handler(RequestValidationError)
    async def _validation(request: Request, error: RequestValidationError) -> JSONResponse:
        errors = error.errors()
        # Сначала проверяем именно битый JSON -> 400
        if any(item.get("type") == "json_invalid" for item in errors):
            return problem(
                request,
                400,
                "bad-request",
                "Тело запроса не разобрано",
                detail="Ожидался корректный JSON",
            )
        # Если пришёл text/* -> 415
        if request.headers.get("content-type", "").startswith("text/"):
            return problem(
                request,
                415,
                "unsupported-media-type",
                "Неверный тип содержимого",
                detail="Тело должно быть application/json",
            )
        return problem(
            request,
            422,
            "validation-failed",
            "Данные не прошли проверку",
            detail="Проверьте перечисленные поля",
            errors=[
                {"field": ".".join(str(p) for p in item["loc"][1:]), "message": item["msg"]}
                for item in errors
            ],
        )

    @app.exception_handler(Exception)
    async def _unexpected(request: Request, error: Exception) -> JSONResponse:
        """Подробности — в журнал, не клиенту; связь через request_id."""
        structlog.get_logger().exception("unhandled_error", path=request.url.path)
        return problem(
            request,
            500,
            "internal-error",
            "Внутренняя ошибка",
            detail="Обратитесь в поддержку, указав request_id",
        )


def _retry_after(error: RateLimitExceeded) -> int:
    """Секунды до разрешения из сообщения лимитера."""
    import re

    match = re.search(r"(\d+) с", str(error))
    return int(match.group(1)) if match else 60
