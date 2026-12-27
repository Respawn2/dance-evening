"""ЛР 4Б: операции с записями — создание и прекращение.

Создание: пользователь берётся из маркера (AC-04.2), тело его не задаёт
и user_id в теле отвергается; заголовок Idempotency-Key превращает повтор
того же запроса в тот же ответ (200), чужое тело с тем же ключом — 422.
Прекращение: один обработчик на отмена посетителем и снятие организатором
(решение resources.md); чужая запись — 404, не 403.
"""

import hashlib
import json
from dataclasses import asdict
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Header, Request, Response
from pydantic import BaseModel, Field

from evenings.api.dependencies import registration_service
from evenings.api.security import require_user
from evenings.domain.errors import EveningNotFound, IdempotencyKeyReused
from evenings.domain.models import (
    DanceRole,
    Evening,
    EveningId,
    Registration,
    RegistrationId,
    RegistrationRequest,
    UserId,
)
from evenings.services.after_commit import AfterCommitEventBus
from evenings.services.tokens import CurrentUser

router = APIRouter(tags=["registrations"])


class CreateRegistrationRequest(BaseModel):
    """Тело записи; user_id в теле отвергается — владелец из маркера (AC-04.2)."""

    model_config = {"extra": "forbid"}

    dance_role: DanceRole | None = None


class CancellationRequest(BaseModel):
    """Причина обязательна организатору-снимающему; посетителю не нужна."""

    reason: str | None = Field(default=None, max_length=500)


class RegistrationResponse(BaseModel):
    id: str
    evening_id: str
    user_id: str
    dance_role: DanceRole | None
    status: str
    # Добавлено по требованию потребителя (ЛР 8): подтверждение записи и
    # список «Мои записи» показывают вечер без второго запроса. Необязательные:
    # экземпляр сервера прежней версии их не присылает, клиент готов к этому
    evening_title: str | None = None
    evening_starts_at: str | None = None


class RegistrationsPageResponse(BaseModel):
    """«Мои записи»: записи посетителя, свежие сверху."""

    items: list[RegistrationResponse]


@router.post(
    "/v1/evenings/{evening_id}/registrations",
    status_code=201,
    response_model=RegistrationResponse,
    summary="Записаться на вечер",
)
async def create_registration(
    request: Request,
    response: Response,
    evening_id: UUID,
    payload: CreateRegistrationRequest,
    user: Annotated[CurrentUser, Depends(require_user)],
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
) -> RegistrationResponse:
    """FR-04: запись посетителем; пользователь — из маркера, не из тела."""
    body_hash = _body_hash(payload)
    replayed = _replay_if_known(request, idempotency_key, body_hash)
    if replayed is not None:
        response.status_code = 200  # повтор ключа: тот же ответ, статус повтора
        return replayed

    async with request.app.state.make_store() as store:
        # События копятся, пока транзакция открыта; в брокер уходят после
        # фиксации — откат отбрасывает их (ЛР 6А, шаг 3)
        events = AfterCommitEventBus(request.app.state.event_bus)
        service = registration_service(store, events)
        registration = await service.create(
            RegistrationRequest(
                evening_id=EveningId(str(evening_id)),
                user_id=UserId(user.id),
                dance_role=payload.dance_role or DanceRole.NONE,
            )
        )
        evening = _known_evening(await store.evenings_repository.get(registration.evening_id))
        if idempotency_key is not None:
            _remember(request, idempotency_key, body_hash, registration, evening)

    await events.flush()
    return _to_response(registration, evening)


@router.post(
    "/v1/registrations/{registration_id}/cancellation",
    status_code=201,
    response_model=RegistrationResponse,
    summary="Отмена или снятие записи",
)
async def cancel_registration(
    request: Request,
    registration_id: UUID,
    user: Annotated[CurrentUser, Depends(require_user)],
    payload: CancellationRequest | None = None,
) -> RegistrationResponse:
    """FR-05/FR-21: отмена посетителем или снятие организатором с причиной."""
    reason = payload.reason if payload is not None else None
    async with request.app.state.make_store() as store:
        events = AfterCommitEventBus(request.app.state.event_bus)
        service = registration_service(store, events)
        registration = await service.cancel(
            registration_id=RegistrationId(str(registration_id)),
            requester_id=UserId(user.id),
            requester_role=user.role,
            reason=reason,
        )
        evening = _known_evening(await store.evenings_repository.get(registration.evening_id))
    await events.flush()
    return _to_response(registration, evening)


@router.get(
    "/v1/registrations",
    response_model=RegistrationsPageResponse,
    summary="Мои записи",
)
async def list_registrations(
    request: Request,
    user: Annotated[CurrentUser, Depends(require_user)],
) -> RegistrationsPageResponse:
    """ЛР 8, запрос потребителя: записи посетителя с названиями вечеров.

    До появления клиента операции не было: список было нечем показать и
    нечего было отменять. Названия вечеров дочитываются здесь — по одному
    запросу на встречающийся вечер; список личный, вечеров в нём единицы.
    Запрос по пользователю идёт по индексу миграции 0004
    (registrations_user_recent_idx), который до этого ждал свою операцию.
    """
    items: list[RegistrationResponse] = []
    async with request.app.state.make_store() as store:
        registrations = await store.registrations_repository.list_by_user(UserId(user.id))
        evenings: dict[EveningId, Evening] = {}
        for registration in registrations:
            evening_id = registration.evening_id
            if evening_id not in evenings:
                evening = await store.evenings_repository.get(evening_id)
                if evening is not None:
                    evenings[evening_id] = evening
            evening = evenings.get(evening_id)
            if evening is not None:
                items.append(_to_response(registration, evening))
    return RegistrationsPageResponse(items=items)


# --- Идемпотентность: хеш тела и память ключей на процесс ---------------


def _body_hash(payload: CreateRegistrationRequest) -> str:
    """Хеш канонического тела: порядок полей не влияет на результат."""
    return hashlib.sha256(
        json.dumps({"dance_role": payload.dance_role}, sort_keys=True).encode()
    ).hexdigest()


def _replay_if_known(
    request: Request, key: str | None, body_hash: str
) -> RegistrationResponse | None:
    """Повтор ключа с тем же телом — та же запись (200); с другим — 422."""
    if key is None:
        return None
    store: dict[str, dict[str, str]] | None = getattr(request.app.state, "idempotency", None)
    entry = store.get(key) if store is not None else None
    if entry is None:
        return None
    if entry["body_hash"] != body_hash:
        raise IdempotencyKeyReused("ключ уже использован с другим телом")
    return RegistrationResponse.model_validate_json(entry["response_json"])


def _remember(
    request: Request,
    key: str,
    body_hash: str,
    registration: Registration,
    evening: Evening,
) -> None:
    """Запомнить ответ ключа; в PostgreSQL — таблица 0008, здесь — процесс."""
    store: dict[str, dict[str, str]] | None = getattr(request.app.state, "idempotency", None)
    if store is None:
        store = {}
        request.app.state.idempotency = store
    store[key] = {
        "body_hash": body_hash,
        "response_json": _to_response(registration, evening).model_dump_json(),
    }


def _known_evening(evening: Evening | None) -> Evening:
    """Вечер только что найден сценарием; исчезнуть он не мог (записи не удаляют)."""
    if evening is None:
        raise EveningNotFound("evening of the registration")
    return evening


def _to_response(registration: Registration, evening: Evening) -> RegistrationResponse:
    """Внутри отсутствие роли — DanceRole.NONE, наружу показывается как null.

    Название и начало вечера — по требованию потребителя (ЛР 8): подтверждение
    и список показывают их без второго запроса.
    """
    data = asdict(registration)
    dance_role = data["dance_role"]
    return RegistrationResponse(
        id=str(data["id"]),
        evening_id=str(data["evening_id"]),
        user_id=str(data["user_id"]),
        dance_role=None if dance_role in (None, DanceRole.NONE) else dance_role,
        status=str(data["status"]),
        evening_title=evening.title,
        evening_starts_at=evening.interval.starts_at.isoformat(),
    )
