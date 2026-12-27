"""ЛР 4Б, шаг 3: единый формат ошибки — RFC 9457 + request_id.

Таблица соответствия ошибки коду — одна на весь API (слой доставки);
обработчики не выбирают коды состояния. В ответе 500 нет подробностей:
они уходят в журнал, связь — через request_id.
"""

import json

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
    headers: dict[str, str] | None = None,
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
        headers=headers or None,
    )


def register_error_handlers(app: FastAPI) -> None:
    """Зарегистрировать обработчики единого формата на приложении."""

    @app.exception_handler(DomainError)
    async def _domain(request: Request, error: DomainError) -> JSONResponse:
        status, slug, title = _BY_ERROR.get(type(error), (422, "domain-error", "Нарушено правило"))
        detail = str(error)
        extra: dict[str, object] = {}
        headers: dict[str, str] = {}
        if isinstance(error, RateLimitExceeded):
            retry_after = _retry_after(error)
            extra["retry_after"] = retry_after
            headers["retry-after"] = str(retry_after)
        return problem(request, status, slug, title, detail, headers=headers or None, **extra)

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

    @app.exception_handler(StarletteHTTPException)
    async def _http_exception(request: Request, error: StarletteHTTPException) -> JSONResponse:
        """Starlette/FastAPI-ошибки — в единый формат.

        Сюда попадает и 400 «There was an error parsing the body»: FastAPI
        заворачивает сбой чтения тела (не-UTF-8 байты) в HTTPException с
        дефолтным application/json — мимо RFC 9457.
        """
        status = error.status_code
        slug = {
            400: "bad-request",
            404: "not-found",
            405: "method-not-allowed",
            415: "unsupported-media-type",
        }.get(status, f"http-{status}")
        # detail у FastAPI-оборачиваний — человекочитаемая фраза; у прямых
        # Starlette-ответов тоже. Заголовок берём по коду, detail — как есть.
        titles = {
            400: "Тело запроса не разобрано",
            404: "Не найдено",
            405: "Метод не поддерживается",
            415: "Неверный тип содержимого",
        }
        title = titles.get(status, "Ошибка запроса")
        # RFC 9110: 405 обязан нести Allow со списком ДОПУСТИМЫХ методов.
        # Карта «путь → методы» собрана из роутеров при старте (app.state):
        # Starlette отдаёт Allow только первого совпавшего маршрута —
        # у путей с GET и POST это неполный список.
        headers = dict(error.headers or {})
        if status == 405:
            route_map: dict[str, set[str]] = getattr(request.app.state, "allowed_methods", {})
            allowed = set(route_map.get(request.url.path, set()))
            if "GET" in allowed:
                allowed.add("HEAD")
            if allowed:
                headers["allow"] = ", ".join(sorted(allowed))
        return problem(
            request,
            status,
            slug,
            title,
            detail=str(error.detail),
            headers=headers or None,
        )

    @app.exception_handler(ValueError)
    async def _value_error(request: Request, error: ValueError) -> JSONResponse:
        """Нечитаемые байты тела (не UTF-8) — Starlette бросает до FastAPI.

        Родитель UnicodeDecodeError; сюда попадают и битые тела без
        Content-Length-манипуляций. 400 в едином формате — не в дефолтном
        application/json от Starlette.
        """
        if isinstance(error, json.JSONDecodeError):
            return await _json_decode(request, error)
        return problem(
            request,
            400,
            "bad-request",
            "Тело запроса не разобрано",
            detail="Ожидался корректный JSON в UTF-8",
        )

    @app.exception_handler(RequestValidationError)
    async def _validation(request: Request, error: RequestValidationError) -> JSONResponse:
        # Тело не в JSON: FastAPI отвергает до разбора — это 415, не 422
        if any(
            item.get("type") == "json_invalid"
            or (
                item.get("type") == "missing"
                and request.headers.get("content-type", "").startswith("text/")
            )
            for item in error.errors()
        ) or (
            request.headers.get("content-type", "").startswith("text/")
            and any(item.get("type") == "string_type" for item in error.errors())
        ):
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
                for item in error.errors()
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
