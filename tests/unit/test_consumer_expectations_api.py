"""ЛР 8: ожидания потребителя, закрытые правкой сервера.

Клиент «Вечеров» (frontend/) пользуется этими полями и операциями.
На работающем сервисе их проверяют контрактные тесты клиента
(frontend/tests/contract); здесь — те же обещания на быстром хранилище
в памяти. Все правки обратно совместимы: новая операция и новые поля
ответа (docs/api/consumer-expectations.md).
"""

from fastapi.testclient import TestClient

DANCE = "eeeeeeee-0000-4000-8000-000000000001"
QUIZ = "eeeeeeee-0000-4000-8000-000000000002"
DANCE_TITLE = "Бачата в баре «Ленинград»"
QUIZ_TITLE = "Квиз-вечер: музыка 90-х"


def _auth(tokens: dict[str, str], who: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {tokens[who]}"}


def test_evening_page_tells_which_roles_the_registration_accepts(client: TestClient) -> None:
    """Форма записи строится по полю, а не по копии таблицы категорий клиента."""
    dance = client.get(f"/v1/evenings/{DANCE}")
    quiz = client.get(f"/v1/evenings/{QUIZ}")

    assert dance.status_code == 200
    assert dance.json()["allowed_dance_roles"] == ["leader", "follower"]
    assert quiz.json()["allowed_dance_roles"] == []


def test_created_registration_names_the_evening(client: TestClient, tokens: dict[str, str]) -> None:
    """Подтверждение показывается без второго запроса за названием вечера."""
    response = client.post(
        f"/v1/evenings/{DANCE}/registrations",
        json={"dance_role": "follower"},
        headers=_auth(tokens, "alice"),
    )

    assert response.status_code == 201
    body = response.json()
    assert body["evening_title"] == DANCE_TITLE
    assert body["evening_starts_at"] == "2030-11-15T20:00:00+00:00"


def test_idempotent_replay_returns_the_same_named_evening(
    client: TestClient, tokens: dict[str, str]
) -> None:
    """Повтор ключа присылает тот же ответ — вместе с названием вечера."""
    headers = {**_auth(tokens, "alice"), "Idempotency-Key": "order-1"}
    first = client.post(
        f"/v1/evenings/{DANCE}/registrations", json={"dance_role": "leader"}, headers=headers
    )
    replay = client.post(
        f"/v1/evenings/{DANCE}/registrations", json={"dance_role": "leader"}, headers=headers
    )

    assert replay.status_code == 200
    assert replay.json() == first.json()
    assert replay.json()["evening_title"] == DANCE_TITLE


def test_my_registrations_requires_a_token(client: TestClient) -> None:
    response = client.get("/v1/registrations")

    assert response.status_code == 401
    assert response.headers["content-type"].startswith("application/problem+json")


def test_my_registrations_lists_own_with_evening_names(
    client: TestClient, tokens: dict[str, str]
) -> None:
    client.post(
        f"/v1/evenings/{DANCE}/registrations",
        json={"dance_role": "leader"},
        headers=_auth(tokens, "bob"),
    )
    client.post(
        f"/v1/evenings/{DANCE}/registrations",
        json={"dance_role": "follower"},
        headers=_auth(tokens, "alice"),
    )
    client.post(
        f"/v1/evenings/{QUIZ}/registrations",
        json={"dance_role": None},
        headers=_auth(tokens, "alice"),
    )

    response = client.get("/v1/registrations", headers=_auth(tokens, "alice"))

    assert response.status_code == 200
    items = response.json()["items"]
    assert [item["evening_id"] for item in items] == [QUIZ, DANCE]  # свежие сверху
    assert items[0]["dance_role"] is None
    assert items[1]["dance_role"] == "follower"
    assert {item["evening_title"] for item in items} == {DANCE_TITLE, QUIZ_TITLE}
    assert all(item["user_id"] == "u-1" for item in items)
    assert all(item["evening_starts_at"] for item in items)


def test_my_registrations_is_empty_before_the_first_one(
    client: TestClient, tokens: dict[str, str]
) -> None:
    response = client.get("/v1/registrations", headers=_auth(tokens, "alice"))

    assert response.status_code == 200
    assert response.json() == {"items": []}


def test_cancelled_registration_names_the_evening(
    client: TestClient, tokens: dict[str, str]
) -> None:
    created = client.post(
        f"/v1/evenings/{DANCE}/registrations",
        json={"dance_role": "follower"},
        headers=_auth(tokens, "alice"),
    ).json()

    response = client.post(
        f"/v1/registrations/{created['id']}/cancellation", json={}, headers=_auth(tokens, "alice")
    )

    assert response.status_code == 201
    assert response.json()["status"] == "cancelled"
    assert response.json()["evening_title"] == DANCE_TITLE
