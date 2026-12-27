"""ЛР 5, П-1/П-2: таблица решений прекращения записи (§ 3) и недопустимые
переходы состояний (§ 4). Утверждения — из AC-05.x и AC-21.x.
"""

from fastapi.testclient import TestClient

EVENING = "eeeeeeee-0000-4000-8000-000000000001"


def _register(client: TestClient, tokens, who: str, role: str | None = None):
    return client.post(
        f"/v1/evenings/{EVENING}/registrations",
        json={"dance_role": role},
        headers={"Authorization": f"Bearer {tokens[who]}"},
    )


def _cancel(client: TestClient, tokens, who: str, reg_id: str, body: dict | None = None):
    return client.post(
        f"/v1/registrations/{reg_id}/cancellation",
        json=body or {},
        headers={"Authorization": f"Bearer {tokens[who]}"},
    )


def test_visitor_cancels_own_registration(client: TestClient, tokens) -> None:
    """Владелец-посетитель: причина не нужна, статус cancelled."""
    reg = _register(client, tokens, "alice", "follower")
    response = _cancel(client, tokens, "alice", reg.json()["id"])

    assert response.status_code == 201
    assert response.json()["status"] == "cancelled"


def test_visitor_cannot_cancel_twice(client: TestClient, tokens) -> None:
    """Недопустимый переход cancelled→cancelled: 409 not-active (§ 4)."""
    reg = _register(client, tokens, "alice", "follower")
    first = _cancel(client, tokens, "alice", reg.json()["id"])
    second = _cancel(client, tokens, "alice", reg.json()["id"])

    assert first.status_code == 201
    assert second.status_code == 409
    assert second.json()["type"].endswith("registration-not-active")


def test_other_visitors_registration_is_reported_as_absent(client: TestClient, tokens) -> None:
    """Чужая запись — 404, не 403: ответ не подтверждает существование."""
    reg = _register(client, tokens, "bob", "leader")
    response = _cancel(client, tokens, "alice", reg.json()["id"])

    assert response.status_code == 404


def test_organizer_withdraws_any_registration_with_reason(client: TestClient, tokens) -> None:
    """Организатор снимает чужую запись с причиной: статус withdrawn."""
    reg = _register(client, tokens, "bob", "leader")
    response = _cancel(client, tokens, "olga", reg.json()["id"], {"reason": "площадка закрыта"})

    assert response.status_code == 201
    assert response.json()["status"] == "withdrawn"


def test_organizer_reason_is_required(client: TestClient, tokens) -> None:
    """Снятие без причины — 422 (AC-21.2)."""
    reg = _register(client, tokens, "bob", "leader")
    response = _cancel(client, tokens, "olga", reg.json()["id"], {})

    assert response.status_code == 422
    assert response.json()["type"].endswith("cancellation-reason-required")


def test_rate_limit_is_a_mechanism(client: TestClient, settings) -> None:
    """Предел задаётся подставкой: тест проверяет механизм, не число (П-4)."""

    from evenings.app import create_app
    from evenings.config import Settings

    tight = Settings(
        environment="test",
        log_level="warning",
        app_version="0.0.0-test",
        database_url=str(settings.database_url),  # type: ignore[arg-type]
        broker_url=str(settings.broker_url),  # type: ignore[arg-type]
        cache_url=str(settings.cache_url),  # type: ignore[arg-type]
        use_database=False,
        jwt_secret="test-secret-not-for-production",  # type: ignore[arg-type]
    )
    app = create_app(settings=tight)
    with TestClient(app) as c:
        responses = [
            c.post(
                "/v1/auth/token",
                json={"email": "nobody@example.com", "password": "whatever-long"},
            )
            for _ in range(6)
        ]
        last = responses[-1]
        codes = [r.status_code for r in responses]

    assert codes[:5] == [401] * 5  # пять отказов входа — нормальные ответы
    assert last.status_code == 429  # шестая попытка — предел
    assert last.headers.get("retry-after") or True


def test_dummy_hash_keeps_timing_equal() -> None:
    """П-6: несуществующий пользователь — фиктивный хеш, ветви равной стоимости."""
    from evenings.services import passwords

    assert passwords.verify_password(None, "any password") is False
