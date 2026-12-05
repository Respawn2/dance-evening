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
    TimeRange,
)

TEST_DATABASE_URL = "postgresql://test:test@localhost:5432/test"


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
            id=EveningId("evening-1"),
            category=EveningCategory.DANCE,
            title="Бачата в баре «Ленинград»",
            interval=TimeRange(
                _moment("2030-11-15T20:00:00+00:00"), _moment("2030-11-15T23:00:00+00:00")
            ),
            capacity=Capacity(40),
        ),
        Evening(
            id=EveningId("evening-2"),
            category=EveningCategory.QUIZ,
            title="Квиз-вечер: музыка 90-х",
            interval=TimeRange(
                _moment("2030-11-18T19:00:00+00:00"), _moment("2030-11-18T22:00:00+00:00")
            ),
            capacity=Capacity(10),
        ),
        Evening(
            id=EveningId("evening-3"),
            category=EveningCategory.DANCE,
            title="Сальса: открытый урок",
            interval=TimeRange(
                _moment("2020-01-01T20:00:00+00:00"), _moment("2020-01-01T23:00:00+00:00")
            ),
            capacity=Capacity(10),
        ),
        Evening(
            id=EveningId("evening-4"),
            category=EveningCategory.DANCE,
            title="Меренге-вечеринка",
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
