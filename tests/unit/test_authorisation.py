"""ЛР 4Б: проверка подлинности и прав — чаще всего ломаемая часть API.

Маркеры вида refresh не принимаются как access (проверка typ), срок
действия проверяется, чужая запись — 404 (не 403: не подтверждает
существование), повышение прав — 403, массовое присвоение — 422.
"""

from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient

from evenings.domain.models import Role, UserId
from evenings.services.tokens import decode_token, issue_tokens

SECRET = "test-secret-not-for-production"


def _token(pair: dict[str, str]) -> str:
    return pair["access_token"]


@pytest.fixture
def pair() -> dict[str, str]:
    """Пара маркеров Алисы-посетителя."""
    issued = issue_tokens(UserId("u-1"), Role.VISITOR, SECRET)
    return {
        "access_token": issued.access_token,
        "refresh_token": issued.refresh_token,
    }


@pytest.fixture
def organizer_pair() -> dict[str, str]:
    issued = issue_tokens(UserId("u-3"), Role.ORGANIZER, SECRET)
    return {"access_token": issued.access_token}


@pytest.fixture
def expired_token() -> str:
    """Истёкший маркер: exp в прошлом."""
    import jwt

    return jwt.encode(
        {
            "sub": "u-1",
            "role": "visitor",
            "typ": "access",
            "iat": int(datetime.now(UTC).timestamp()) - 3600,
            "exp": int(datetime.now(UTC).timestamp()) - 60,
        },
        SECRET,
        algorithm="HS256",
    )


def test_refresh_token_is_not_accepted_as_access_token(
    client: TestClient, pair: dict[str, str]
) -> None:
    """Падает, как только проверка typ снята: refresh прожил бы как access."""
    response = client.post(
        "/v1/evenings/evening-1/registrations",
        json={"dance_role": "follower"},
        headers={"Authorization": f"Bearer {pair['refresh_token']}"},
    )

    assert response.status_code == 401


def test_expired_token_is_rejected(client: TestClient, expired_token: str) -> None:
    response = client.post(
        "/v1/evenings/evening-1/registrations",
        json={"dance_role": "follower"},
        headers={"Authorization": f"Bearer {expired_token}"},
    )

    assert response.status_code == 401


def test_forged_token_is_rejected(client: TestClient) -> None:
    """Маркер, подписанный другим секретом, не проходит."""
    import jwt

    forged = jwt.encode(
        {"sub": "u-1", "role": "organizer", "typ": "access", "exp": 9999999999},
        "wrong-secret",
        algorithm="HS256",
    )
    response = client.post(
        "/v1/evenings/evening-1/registrations",
        json={"dance_role": "follower"},
        headers={"Authorization": f"Bearer {forged}"},
    )

    assert response.status_code == 401


def test_organizer_only_operation_rejects_visitor(
    client: TestClient, tokens: dict[str, str]
) -> None:
    """Создание вечера — право организатора; посетителю 403, не 401."""
    response = client.post(
        "/v1/evenings",
        json={
            "category": "dance",
            "title": "Тест",
            "venue_name": "Бар",
            "starts_at": "2031-03-01T17:00:00Z",
            "ends_at": "2031-03-01T20:00:00Z",
            "capacity": 10,
            "price_leader_rub": 700,
            "price_follower_rub": 500,
        },
        headers={"Authorization": f"Bearer {tokens['alice']}"},
    )

    assert response.status_code == 403
    assert response.json()["type"].endswith("forbidden")


def test_role_cannot_be_raised_through_the_token_role_claim(
    client: TestClient,
) -> None:
    """Роль в маркере подписана: подделка роли не проходит подпись."""
    import jwt

    forged = jwt.encode(
        {"sub": "u-1", "role": "organizer", "typ": "access", "exp": 9999999999},
        "another-wrong-secret",
        algorithm="HS256",
    )
    response = client.post(
        "/v1/evenings",
        json={
            "category": "dance",
            "title": "Тест",
            "venue_name": "Бар",
            "starts_at": "2031-03-01T17:00:00Z",
            "ends_at": "2031-03-01T20:00:00Z",
            "capacity": 10,
            "price_leader_rub": 700,
            "price_follower_rub": 500,
        },
        headers={"Authorization": f"Bearer {forged}"},
    )

    assert response.status_code == 401


def test_organizer_can_create_evening(client: TestClient, tokens: dict[str, str]) -> None:
    response = client.post(
        "/v1/evenings",
        json={
            "category": "dance",
            "title": "Сальса-вечер",
            "venue_name": "Бар «Ленинград»",
            "starts_at": "2031-03-01T17:00:00Z",
            "ends_at": "2031-03-01T20:00:00Z",
            "capacity": 30,
            "price_leader_rub": 700,
            "price_follower_rub": 500,
        },
        headers={"Authorization": f"Bearer {tokens['olga']}"},
    )

    assert response.status_code == 201
    body = response.json()
    assert body["title"] == "Сальса-вечер"
    assert body["organizer_id"] == "u-3"
    assert body["status"] == "announced"


def test_token_pair_round_trip(pair: dict[str, str]) -> None:
    """Выдача и разбор: sub и role возвращаются."""
    user = decode_token(pair["access_token"], "access", SECRET)

    assert user.id == "u-1"
    assert user.role is Role.VISITOR


def test_refresh_token_decodes_only_as_refresh(pair: dict[str, str]) -> None:
    from evenings.domain.errors import InvalidCredentials

    with pytest.raises(InvalidCredentials):
        decode_token(pair["refresh_token"], "access", SECRET)
