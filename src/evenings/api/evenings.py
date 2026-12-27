"""ЛР 4Б: обработчики вечеров.

Создание вечера — право организатора (AC-03.2): организатор берётся
из маркера, тело его не задаёт. Чтения (афиша, страница, состав) открыты.
"""

import uuid
from datetime import datetime
from typing import Annotated
from uuid import UUID

import structlog
from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel, Field

from evenings.api.security import require_organizer
from evenings.domain.errors import DomainError, EveningNotFound
from evenings.domain.models import (
    Capacity,
    DanceRole,
    Evening,
    EveningCategory,
    EveningId,
    EveningStatus,
    TimeRange,
    UserId,
)
from evenings.services.policies import policy_for
from evenings.services.tokens import CurrentUser

router = APIRouter(tags=["evenings"])


def _full(evening: Evening) -> "EveningFullResponse":
    """Полный вид вечера: с организатором и вместимостью."""
    return EveningFullResponse(
        id=str(evening.id),
        category=evening.category.value,
        title=evening.title,
        venue_name=evening.venue_name,
        starts_at=evening.interval.starts_at.isoformat(),
        ends_at=evening.interval.ends_at.isoformat(),
        status=evening.status.value,
        organizer_id=str(evening.organizer_id),
        capacity=evening.capacity,
        price_leader_rub=evening.price_leader_rub,
        price_follower_rub=evening.price_follower_rub,
        allowed_dance_roles=_allowed_dance_roles(evening.category),
    )


def _allowed_dance_roles(category: EveningCategory) -> list[str]:
    """Какие роли в паре примет запись на вечер — из политики категории.

    Добавлено по требованию потребителя (ЛР 8): иначе клиент держал бы копию
    таблицы политик и новая танцевальная категория ломала бы форму записи.
    """
    allowed = policy_for(category).allowed_roles
    return [role.value for role in (DanceRole.LEADER, DanceRole.FOLLOWER) if role in allowed]


class CreateEveningRequest(BaseModel):
    """Тело создания вечера (FR-03); организатора в теле нет — он из маркера."""

    category: EveningCategory
    title: str = Field(min_length=1, max_length=200)
    venue_name: str = Field(min_length=1, max_length=200)
    starts_at: str = Field(examples=["2030-12-05T17:00:00Z"])
    ends_at: str = Field(examples=["2030-12-05T20:00:00Z"])
    capacity: int = Field(ge=1, le=1000)
    price_leader_rub: int = Field(ge=0)
    price_follower_rub: int = Field(ge=0)
    imbalance_threshold: int = Field(default=5, ge=1, le=100)
    max_discount_percent: int = Field(default=50, ge=0, le=100)


class EveningSummaryResponse(BaseModel):
    """Афишный вечера-краткий вид: цены и статус."""

    id: str
    category: str
    title: str
    venue_name: str
    starts_at: str
    ends_at: str
    status: str
    price_leader_rub: int
    price_follower_rub: int


class EveningsPageResponse(BaseModel):
    """Страница афиши: вечера по дате."""

    items: list[EveningSummaryResponse]


class AttendanceCounts(BaseModel):
    leaders: int
    followers: int
    total: int


class AttendanceParticipant(BaseModel):
    nickname: str
    dance_role: str | None


class AttendanceResponse(BaseModel):
    """Состав «Кто идёт»: счётчики и ники с ролями."""

    counts: AttendanceCounts
    participants: list[AttendanceParticipant]


class EveningFullResponse(BaseModel):
    """Страница вечера: с организатором и вместимостью."""

    id: str
    category: str
    title: str
    venue_name: str
    starts_at: str
    ends_at: str
    status: str
    organizer_id: str
    capacity: int
    price_leader_rub: int
    price_follower_rub: int
    # Добавлено по требованию потребителя (ЛР 8): роли, которые примет запись.
    # Пусто у нетанцевальных категорий — клиент не предлагает выбор роли
    allowed_dance_roles: list[str]


@router.post(
    "/v1/evenings",
    status_code=201,
    response_model=EveningFullResponse,
)
async def create_evening(
    request: Request,
    payload: CreateEveningRequest,
    organizer: Annotated[CurrentUser, Depends(require_organizer)],
) -> EveningFullResponse:
    """FR-03: вечер создаёт организатор из маркера (AC-03.2)."""
    organizer_id = UserId(organizer.id)
    evening_id = EveningId(str(uuid.uuid4()))
    starts = datetime.fromisoformat(payload.starts_at.replace("Z", "+00:00"))
    ends = datetime.fromisoformat(payload.ends_at.replace("Z", "+00:00"))

    async with request.app.state.make_store() as store:
        try:
            evening = Evening(
                id=evening_id,
                category=payload.category,
                title=payload.title,
                venue_name=payload.venue_name,
                interval=TimeRange(starts, ends),
                capacity=Capacity(payload.capacity),
                price_leader_rub=payload.price_leader_rub,
                price_follower_rub=payload.price_follower_rub,
                imbalance_threshold=payload.imbalance_threshold,
                max_discount_percent=payload.max_discount_percent,
                status=EveningStatus.ANNOUNCED,
                organizer_id=organizer_id,
            )
            await store.evenings_repository.add(evening)
        except DomainError as error:
            raise error  # единый обработчик errors.py выберет код

    structlog.get_logger().info(
        "evening_created", evening_id=str(evening_id), organizer_id=str(organizer_id)
    )
    return EveningFullResponse(
        id=str(evening_id),
        category=payload.category.value,
        title=payload.title,
        venue_name=payload.venue_name,
        starts_at=payload.starts_at,
        ends_at=payload.ends_at,
        status=EveningStatus.ANNOUNCED.value,
        organizer_id=str(organizer_id),
        capacity=payload.capacity,
        price_leader_rub=payload.price_leader_rub,
        price_follower_rub=payload.price_follower_rub,
        allowed_dance_roles=_allowed_dance_roles(payload.category),
    )


@router.get(
    "/v1/evenings",
    response_model=EveningsPageResponse,
    summary="Афиша вечеров",
)
async def list_evenings(
    request: Request,
    category: Annotated[EveningCategory | None, Query()] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
) -> EveningsPageResponse:
    """FR-01: публичная афиша — анонсированные вечера по дате.

    NFR-01 (ЛР 6А): повторные запросы обслуживаются из кеша рядом;
    отказ кеша — промах: читаем из базы, медленнее, но отвечаем.
    """
    query = request.app.state.affiche_query
    async with request.app.state.make_store() as store:
        query.bind(store.evenings_repository)
        evenings = await query.announced(category.value if category else None)
    return EveningsPageResponse(items=[_summary(e) for e in evenings[:limit]])


def _summary(evening: Evening) -> EveningSummaryResponse:
    return EveningSummaryResponse(
        id=str(evening.id),
        category=evening.category.value,
        title=evening.title,
        venue_name=evening.venue_name,
        starts_at=evening.interval.starts_at.isoformat(),
        ends_at=evening.interval.ends_at.isoformat(),
        status=evening.status.value,
        price_leader_rub=evening.price_leader_rub,
        price_follower_rub=evening.price_follower_rub,
    )


@router.get(
    "/v1/evenings/{evening_id}",
    response_model=EveningFullResponse,
    summary="Вечер с текущими ценами",
)
async def get_evening(request: Request, evening_id: UUID) -> EveningFullResponse:
    """FR-02: публичная страница вечера; цены — в ответе (решение resources.md)."""
    async with request.app.state.make_store() as store:
        evening = await store.evenings_repository.get(EveningId(str(evening_id)))
    if evening is None:
        raise EveningNotFound(f"evening {evening_id}")
    return _full(evening)


@router.get(
    "/v1/evenings/{evening_id}/attendance",
    response_model=AttendanceResponse,
    summary="Состав «Кто идёт»",
)
async def get_attendance(request: Request, evening_id: UUID) -> AttendanceResponse:
    """FR-06: публичный состав записей с ролями и счётчиками.

    NFR-01 (ЛР 6А, шаг 4): состав кешируется рядом, срок жизни из
    настроек; сброс при изменении — событием registration.* (шаг 5);
    отказ кеша — промах: читаем из базы.
    """
    key = f"attendance:{evening_id}"
    cached = await request.app.state.cache.get(key)
    if cached is not None:
        return AttendanceResponse.model_validate(cached)

    async with request.app.state.make_store() as store:
        evening = await store.evenings_repository.get(EveningId(str(evening_id)))
        if evening is None:
            raise EveningNotFound(f"evening {evening_id}")
        pairs = await store.registrations_repository.attendance(EveningId(str(evening_id)))

    leaders = sum(1 for _, role in pairs if role == "leader")
    followers = sum(1 for _, role in pairs if role == "follower")
    response = AttendanceResponse(
        counts=AttendanceCounts(leaders=leaders, followers=followers, total=len(pairs)),
        participants=[
            AttendanceParticipant(
                nickname=nickname,
                dance_role=None if role == "none" else role,
            )
            for nickname, role in pairs
        ],
    )
    await request.app.state.cache.set(
        key,
        response.model_dump(mode="json"),
        ttl=request.app.state.attendance_ttl,
    )
    return response
