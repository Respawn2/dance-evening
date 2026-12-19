"""LR 4B: behavior of registration operations - contract v1 with token.

Demo evenings `evening-1`..`evening-4` are seeded by conftest into the
in-memory store; the visitor identity comes from the token (AC-04.2),
`user_id` in the body is rejected as mass assignment.
"""

from fastapi.testclient import TestClient


def _auth(tokens: dict[str, str], who: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {tokens[who]}"}


def test_registration_is_created(client: TestClient, tokens: dict[str, str]) -> None:
    response = client.post(
        "/v1/evenings/eeeeeeee-0000-4000-8000-000000000001/registrations",
        json={"dance_role": "follower"},
        headers=_auth(tokens, "alice"),
    )

    assert response.status_code == 201
    body = response.json()
    assert body["evening_id"] == "eeeeeeee-0000-4000-8000-000000000001"
    assert body["dance_role"] == "follower"
    assert body["status"] == "active"
    assert body["id"]


def test_request_without_token_is_rejected(client: TestClient, tokens: dict[str, str]) -> None:
    response = client.post(
        "/v1/evenings/eeeeeeee-0000-4000-8000-000000000001/registrations", json={}
    )

    assert response.status_code == 401
    assert response.headers["content-type"].startswith("application/problem+json")


def test_user_id_in_the_body_is_rejected(client: TestClient, tokens: dict[str, str]) -> None:
    """Mass assignment: the owner comes from the token, never from the body."""
    response = client.post(
        "/v1/evenings/eeeeeeee-0000-4000-8000-000000000001/registrations",
        json={"dance_role": "follower", "user_id": "someone-else"},
        headers=_auth(tokens, "alice"),
    )

    assert response.status_code == 422


def test_duplicate_registration_is_rejected(client: TestClient, tokens: dict[str, str]) -> None:
    payload = {"dance_role": "leader"}

    client.post(
        "/v1/evenings/eeeeeeee-0000-4000-8000-000000000001/registrations",
        json=payload,
        headers=_auth(tokens, "bob"),
    )
    response = client.post(
        "/v1/evenings/eeeeeeee-0000-4000-8000-000000000001/registrations",
        json=payload,
        headers=_auth(tokens, "bob"),
    )

    assert response.status_code == 409
    assert response.json()["type"].endswith("already-registered")


def test_capacity_is_enforced(client: TestClient, tokens: dict[str, str]) -> None:
    """evening-4 has capacity of exactly one seat: the boundary of AC-04.3."""
    first = client.post(
        "/v1/evenings/eeeeeeee-0000-4000-8000-000000000004/registrations",
        json={"dance_role": "follower"},
        headers=_auth(tokens, "alice"),
    )
    second = client.post(
        "/v1/evenings/eeeeeeee-0000-4000-8000-000000000004/registrations",
        json={"dance_role": "leader"},
        headers=_auth(tokens, "bob"),
    )

    assert first.status_code == 201
    assert second.status_code == 409
    assert second.json()["type"].endswith("evening-full")


def test_dance_role_is_required(client: TestClient, tokens: dict[str, str]) -> None:
    response = client.post(
        "/v1/evenings/eeeeeeee-0000-4000-8000-000000000001/registrations",
        json={},
        headers=_auth(tokens, "alice"),
    )

    assert response.status_code == 422


def test_role_is_rejected_for_non_dance_evening(client: TestClient, tokens: dict[str, str]) -> None:
    response = client.post(
        "/v1/evenings/eeeeeeee-0000-4000-8000-000000000002/registrations",
        json={"dance_role": "leader"},
        headers=_auth(tokens, "alice"),
    )

    assert response.status_code == 422


def test_started_evening_rejects_registration(client: TestClient, tokens: dict[str, str]) -> None:
    response = client.post(
        "/v1/evenings/eeeeeeee-0000-4000-8000-000000000003/registrations",
        json={"dance_role": "follower"},
        headers=_auth(tokens, "alice"),
    )

    assert response.status_code == 409


def test_unknown_evening_is_rejected(client: TestClient, tokens: dict[str, str]) -> None:
    response = client.post(
        "/v1/evenings/eeeeeeee-0000-4000-8000-000000000099/registrations",
        json={"dance_role": "follower"},
        headers=_auth(tokens, "alice"),
    )

    assert response.status_code == 404


def test_idempotency_key_replays_the_same_registration(
    client: TestClient, tokens: dict[str, str]
) -> None:
    """The same key with the same body returns the same registration."""
    headers = {**_auth(tokens, "alice"), "Idempotency-Key": "key-1"}

    first = client.post(
        "/v1/evenings/eeeeeeee-0000-4000-8000-000000000001/registrations",
        json={"dance_role": "follower"},
        headers=headers,
    )
    second = client.post(
        "/v1/evenings/eeeeeeee-0000-4000-8000-000000000001/registrations",
        json={"dance_role": "follower"},
        headers=headers,
    )

    assert first.status_code == 201
    assert second.status_code == 200
    assert second.json()["id"] == first.json()["id"]


def test_idempotency_key_with_other_body_is_rejected(
    client: TestClient, tokens: dict[str, str]
) -> None:
    headers = {**_auth(tokens, "alice"), "Idempotency-Key": "key-2"}

    client.post(
        "/v1/evenings/eeeeeeee-0000-4000-8000-000000000001/registrations",
        json={"dance_role": "follower"},
        headers=headers,
    )
    response = client.post(
        "/v1/evenings/eeeeeeee-0000-4000-8000-000000000002/registrations", json={}, headers=headers
    )

    assert response.status_code == 422
    assert response.json()["type"].endswith("idempotency-key-reused")


def test_validation_error_lists_fields(client: TestClient, tokens: dict[str, str]) -> None:
    response = client.post(
        "/v1/evenings/eeeeeeee-0000-4000-8000-000000000001/registrations",
        json={"dance_role": 42},
        headers=_auth(tokens, "alice"),
    )

    assert response.status_code == 422
    assert response.json()["type"].endswith("validation-failed")
    fields = {e["field"] for e in response.json()["errors"]}
    assert "dance_role" in fields
