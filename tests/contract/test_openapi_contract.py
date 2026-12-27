"""ЛР 4Б, шаг 8: описание и реализация не могут разойтись — это проверяется.

Три проверки: каждый обработчик описан и каждый описанный существует;
каждая закрытая операция объявляет 401; у каждого тела и успешного
ответа есть пример. Порождаемое FastAPI описание — средство сверки,
а источник — docs/api/openapi.yaml (написан до кода).
"""

from pathlib import Path

import yaml

CONTRACT = Path(__file__).resolve().parents[2] / "docs/api/openapi.yaml"
METHODS = {"get", "post", "put", "patch", "delete"}
IGNORED = {"/docs", "/openapi.json", "/redoc", "/health", "/version"}


def _declared() -> dict:
    return yaml.safe_load(CONTRACT.read_text(encoding="utf-8"))


def _declared_paths() -> set[str]:
    return set(_declared()["paths"])


def _resolve(contract: dict, node: dict) -> dict:
    """Follow a local $ref such as '#/components/responses/NotFound'."""
    while isinstance(node, dict) and "$ref" in node:
        target = contract
        for part in node["$ref"].removeprefix("#/").split("/"):
            target = target[part]
        node = target
    return node


def _generated_paths() -> set[str]:
    """Пути, которые действительно обслуживает приложение."""
    from evenings.app import create_app
    from evenings.config import Settings

    settings = Settings(
        environment="test",
        log_level="warning",
        app_version="0.0.0-test",
        database_url="postgresql://test:test@localhost:5432/test",  # type: ignore[arg-type]
        broker_url="amqp://test:test@broker:5672/",  # type: ignore[arg-type]
        cache_url="redis://cache:6379/0",  # type: ignore[arg-type]
        use_database=False,
        jwt_secret="test-secret-not-for-production",  # type: ignore[arg-type]
    )
    app = create_app(settings=settings)
    schema = app.openapi()
    return {p for p in schema["paths"] if p not in IGNORED}


def test_no_handler_without_a_contract() -> None:
    """Обработчик без описания — возможность, о которой никто не обещал."""
    assert _generated_paths() - _declared_paths() == set()


def test_no_contract_without_a_handler() -> None:
    """Описанный путь без обработчика — обещание, которое не сдержано."""
    assert _declared_paths() - _generated_paths() == set()


def test_every_operation_declares_401_when_secured() -> None:
    """Закрытая операция объявляет 401: клиент пишет обработку ошибки."""
    declared = _declared()
    missing = []
    for path, operations in declared["paths"].items():
        for method, operation in operations.items():
            if method not in METHODS:
                continue
            responses = set(operation.get("responses", {}))
            if operation.get("security") == []:  # открытая намеренно
                continue
            if "401" not in responses:
                missing.append(f"{method.upper()} {path}: no 401 response")
    assert not missing, missing


def test_every_operation_has_examples() -> None:
    """Схема перечисляет поля; пример показывает настоящий обмен."""
    declared = _declared()
    missing = []
    for path, operations in declared["paths"].items():
        for method, operation in operations.items():
            if method not in METHODS:
                continue
            name = f"{method.upper()} {path}"
            body = _resolve(declared, operation.get("requestBody", {}))
            for media_type, media in body.get("content", {}).items():
                if not {"example", "examples"} & set(media):
                    missing.append(f"{name}: request {media_type} has no example")
            success = {
                code: _resolve(declared, response)
                for code, response in operation.get("responses", {}).items()
                if str(code).startswith("2")
            }
            if not success:
                missing.append(f"{name}: no successful response")
            for code, response in success.items():
                for media_type, media in response.get("content", {}).items():
                    if not {"example", "examples"} & set(media):
                        missing.append(f"{name}: {code} {media_type} has no example")
    assert not missing, missing
