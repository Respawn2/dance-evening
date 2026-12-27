"""Shared fixtures."""

from collections.abc import Iterator
from datetime import datetime
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from evenings.app import create_app
from evenings.config import Settings
from evenings.domain.models import (
    Capacity,
    Evening,
    EveningCategory,
    EveningId,
    Role,
    TimeRange,
    UserId,
)

TEST_DATABASE_URL = "postgresql://test:test@localhost:5432/test"

TEST_JWT_SECRET = "test-secret-not-for-production"


@pytest.fixture(scope="session")
def jwt_secret() -> str:
    """Секрет маркеров для тестов; совпадает с settings ниже."""
    return TEST_JWT_SECRET


@pytest.fixture(scope="session")
def tokens(jwt_secret: str) -> dict[str, str]:
    """Настоящие маркеры доступа: alice/visitor, bob/visitor, olga/organizer."""
    from evenings.services.tokens import issue_tokens

    return {
        "alice": issue_tokens(UserId("u-1"), Role.VISITOR, jwt_secret).access_token,
        "bob": issue_tokens(UserId("u-2"), Role.VISITOR, jwt_secret).access_token,
        "olga": issue_tokens(UserId("u-3"), Role.ORGANIZER, jwt_secret).access_token,
    }


@pytest.fixture
def settings() -> Settings:
    """Settings for tests: explicit, not read from the developer machine.

    A setting that becomes required in a later work is added here
    and to .env.example in the same commit.
    """
    return Settings(
        environment="test",
        log_level="warning",
        app_version="0.0.0-test",
        database_url=TEST_DATABASE_URL,  # type: ignore[arg-type]
        use_database=False,  # быстрые HTTP-тесты: хранилище в памяти
        jwt_secret=TEST_JWT_SECRET,  # type: ignore[arg-type]
        # ЛР 6А: адреса брокера и кеша фиктивны — публикация при
        # use_database=False не выполняется, api не подключается к брокеру
        broker_url="amqp://test:test@broker:5672/",  # type: ignore[arg-type]
        cache_url="redis://cache:6379/0",  # type: ignore[arg-type]
    )


@pytest.fixture
def client(settings: Settings) -> Iterator[TestClient]:
    """Test client calling the application in-process.

    Демо-вечера — те же, что до ЛР 4А: HTTP-тесты записаны до рефакторинга
    и данных ждут от приложения. При use_database=False фабрика выдаёт один
    MemoryStore на процесс, вечера засеваются в него; интеграционные тесты
    с базой сид получают из seeds/.
    """
    app = create_app(settings=settings)

    async def _seed() -> None:
        async with app.state.make_store() as store:
            store.evenings_repository._evenings.update(
                {evening.id: evening for evening in _demo_evenings()}
            )

    import asyncio

    asyncio.run(_seed())
    with TestClient(app) as test_client:
        yield test_client


def _demo_evenings() -> list[Evening]:
    """Те же демо-вечера, что в ЛР 3: evening-1, -2, -3, -4."""
    return [
        Evening(
            id=EveningId("eeeeeeee-0000-4000-8000-000000000001"),
            category=EveningCategory.DANCE,
            title="Бачата в баре «Ленинград»",
            venue_name="Бар «Ленинград»",
            price_leader_rub=700,
            price_follower_rub=500,
            interval=TimeRange(
                _moment("2030-11-15T20:00:00+00:00"), _moment("2030-11-15T23:00:00+00:00")
            ),
            capacity=Capacity(40),
        ),
        Evening(
            id=EveningId("eeeeeeee-0000-4000-8000-000000000002"),
            category=EveningCategory.QUIZ,
            title="Квиз-вечер: музыка 90-х",
            venue_name="Бар «Ленинград»",
            price_leader_rub=700,
            price_follower_rub=500,
            interval=TimeRange(
                _moment("2030-11-18T19:00:00+00:00"), _moment("2030-11-18T22:00:00+00:00")
            ),
            capacity=Capacity(10),
        ),
        Evening(
            id=EveningId("eeeeeeee-0000-4000-8000-000000000003"),
            category=EveningCategory.DANCE,
            title="Сальса: открытый урок",
            venue_name="Бар «Ленинград»",
            price_leader_rub=700,
            price_follower_rub=500,
            interval=TimeRange(
                _moment("2020-01-01T20:00:00+00:00"), _moment("2020-01-01T23:00:00+00:00")
            ),
            capacity=Capacity(10),
        ),
        Evening(
            id=EveningId("eeeeeeee-0000-4000-8000-000000000004"),
            category=EveningCategory.DANCE,
            title="Меренге-вечеринка",
            venue_name="Бар «Ленинград»",
            price_leader_rub=700,
            price_follower_rub=500,
            interval=TimeRange(
                _moment("2030-11-20T20:00:00+00:00"), _moment("2030-11-20T23:00:00+00:00")
            ),
            capacity=Capacity(1),
        ),
    ]


def _moment(raw: str) -> datetime:
    return datetime.fromisoformat(raw)


@pytest.fixture(autouse=True)
def _clean_environment(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """Keep tests away from the machine: no application variables, no .env.

    Settings read .env from the working directory, so every test runs
    in an empty temporary directory.
    """
    for name in Settings.model_fields:
        monkeypatch.delenv(name.upper(), raising=False)
    monkeypatch.chdir(tmp_path)
