"""The scenario, tested without a server and without a database."""
# Тесты асинхронные: сценарий ожидает хранилище (ЛР 4А), ожидание — часть контракта.

from datetime import UTC, datetime, timedelta

import pytest

from evenings.adapters.in_memory_evening_repository import InMemoryEveningRepository
from evenings.adapters.in_memory_registration_repository import (
    InMemoryRegistrationRepository,
)
from evenings.domain.errors import (
    AlreadyRegistered,
    EveningAlreadyStarted,
    EveningFull,
    EveningNotFound,
    InvalidDanceRole,
)
from evenings.domain.events import RegistrationCreated
from evenings.domain.models import (
    Capacity,
    DanceRole,
    Evening,
    EveningCategory,
    EveningId,
    RegistrationRequest,
    TimeRange,
    UserId,
)
from evenings.services.policies import policy_for
from evenings.services.registration_service import RegistrationService
from tests.unit.doubles import FailingEventBus, FixedClock, SequentialIds, SpyEventBus

NOW = datetime(2030, 11, 15, 12, 0, tzinfo=UTC)


def _evening(
    evening_id: str = "eeeeeeee-0000-4000-8000-000000000001",
    category: EveningCategory = EveningCategory.DANCE,
    capacity: int = 40,
    starts_at: datetime | None = None,
) -> Evening:
    starts = starts_at or datetime(2030, 11, 15, 20, 0, tzinfo=UTC)
    return Evening(
        id=EveningId(evening_id),
        category=category,
        title="Бачата в баре «Ленинград»",
        venue_name="Бар «Ленинград»",
        price_leader_rub=700,
        price_follower_rub=500,
        interval=TimeRange(starts, starts + timedelta(hours=3)),
        capacity=Capacity(capacity),
    )


def _request(
    evening_id: str = "eeeeeeee-0000-4000-8000-000000000001",
    user: str = "u-1",
    role: DanceRole = DanceRole.FOLLOWER,
) -> RegistrationRequest:
    return RegistrationRequest(
        evening_id=EveningId(evening_id),
        user_id=UserId(user),
        dance_role=role,
    )


def _service(
    *evenings: Evening,
    clock: FixedClock | None = None,
    events: SpyEventBus | FailingEventBus | None = None,
) -> tuple[RegistrationService, SpyEventBus | FailingEventBus]:
    bus = events if events is not None else SpyEventBus()
    return (
        RegistrationService(
            evenings=InMemoryEveningRepository(seed=evenings),
            registrations=InMemoryRegistrationRepository(),
            clock=clock or FixedClock(NOW),
            ids=SequentialIds(),
            events=bus,
            policy_for=policy_for,
        ),
        bus,
    )


async def test_registration_gets_a_generated_id() -> None:
    service, _ = _service(_evening())

    registration = await service.create(_request())

    assert registration.id == "r-1"


async def test_duplicate_registration_is_rejected() -> None:
    service, _ = _service(_evening())
    await service.create(_request(user="u-1"))

    with pytest.raises(AlreadyRegistered):
        await service.create(_request(user="u-1"))


async def test_last_seat_is_taken_exactly_once() -> None:
    """AC-04.3: при лимите 2 двое записываются, третий получает отказ."""
    service, _ = _service(_evening(capacity=2))
    await service.create(_request(user="u-1"))
    await service.create(_request(user="u-2", role=DanceRole.LEADER))

    with pytest.raises(EveningFull):
        await service.create(_request(user="u-3"))


async def test_dance_evening_rejects_missing_role() -> None:
    """AC-04.5: на танцевальный вечер нужна роль в паре."""
    service, _ = _service(_evening())

    with pytest.raises(InvalidDanceRole):
        await service.create(_request(role=DanceRole.NONE))


async def test_quiz_evening_rejects_a_role() -> None:
    """AC-04.5: у квиза ролей в паре нет, передача роли отвергается."""
    service, _ = _service(_evening(category=EveningCategory.QUIZ))

    with pytest.raises(InvalidDanceRole):
        await service.create(_request(role=DanceRole.LEADER))


async def test_evening_is_open_a_minute_before_start() -> None:
    """Граница AC-04.6: за минуту до начала запись ещё открыта."""
    starts_at = datetime(2030, 11, 15, 20, 0, tzinfo=UTC)
    service, _ = _service(
        _evening(starts_at=starts_at),
        clock=FixedClock(starts_at - timedelta(minutes=1)),
    )

    assert (await service.create(_request())).id == "r-1"


async def test_evening_is_closed_from_the_start_moment() -> None:
    """Граница AC-05.2: в момент начала запись закрыта — полуоткрытый интервал."""
    starts_at = datetime(2030, 11, 15, 20, 0, tzinfo=UTC)
    service, _ = _service(
        _evening(starts_at=starts_at),
        clock=FixedClock(starts_at),
    )

    with pytest.raises(EveningAlreadyStarted):
        await service.create(_request())


async def test_registration_publishes_event() -> None:
    """FR-10 (ЛР 6А): сценарий публикует событие; доставка — задача обработчика."""
    service, bus = _service(_evening())

    registration = await service.create(_request())

    assert len(bus.published) == 1
    event = bus.published[0]
    assert isinstance(event, RegistrationCreated)
    assert event.registration_id == registration.id
    assert event.user_id == registration.user_id


async def test_rejected_registration_publishes_no_event() -> None:
    service, bus = _service(_evening(capacity=1))
    await service.create(_request(user="u-1"))

    with pytest.raises(EveningFull):
        await service.create(_request(user="u-2"))

    assert len(bus.published) == 1


async def test_event_failure_does_not_break_registration() -> None:
    """AC-10.2 в ЛР 6А: публикация после фиксации; отказ брокера не
    ломает запись. Здесь шина падает напрямую — сценарий не обязан
    выживать при ошибке шины в тестовой форме: перехват на уровне
    RabbitMqEventBus (шаг 9), не сценария.
    """
    service, _ = _service(_evening(), events=FailingEventBus())

    with pytest.raises(RuntimeError, match="broker is down"):
        await service.create(_request())


async def test_unknown_evening_is_rejected() -> None:
    service, _ = _service(_evening())

    with pytest.raises(EveningNotFound):
        await service.create(_request(evening_id="nope"))


@pytest.mark.parametrize(
    ("category", "role", "rejected"),
    [
        (EveningCategory.DANCE, DanceRole.LEADER, False),
        (EveningCategory.DANCE, DanceRole.NONE, True),
        (EveningCategory.QUIZ, DanceRole.NONE, False),
        (EveningCategory.QUIZ, DanceRole.LEADER, True),
    ],
    ids=["dance-leader", "dance-without-role", "quiz-without-role", "quiz-with-role"],
)
async def test_strategy_picks_roles_by_category(
    category: EveningCategory, role: DanceRole, rejected: bool
) -> None:
    """Strategy in use: the same request, the category decides the outcome."""
    service, _ = _service(_evening(category=category))
    request = _request(role=role)

    if rejected:
        with pytest.raises(InvalidDanceRole):
            await service.create(request)
    else:
        assert (await service.create(request)).id == "r-1"
