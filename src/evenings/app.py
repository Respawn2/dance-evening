"""Application factory."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import structlog
from fastapi import FastAPI
from starlette.middleware.base import BaseHTTPMiddleware

from evenings.api import auth, evenings, registrations, system
from evenings.api.dependencies import store_factory
from evenings.api.errors import register_error_handlers
from evenings.api.middleware import request_context
from evenings.api.security_middleware import register_security
from evenings.config import Settings, get_settings
from evenings.logging import configure_logging


class _AuthStore:
    """Обёртка хранилища входа: репозиторий пользователей и пул для закрытия."""

    def __init__(self, users: object, pool: object | None = None) -> None:
        self.users_repository = users
        self.pool = pool


def create_app(settings: Settings | None = None) -> FastAPI:
    """Build the application.

    Settings are an argument rather than a global so that tests can
    build the application with a configuration of their own.
    """
    settings = settings or get_settings()
    configure_logging(settings.log_level, settings.environment)

    make_store = store_factory(
        use_database=settings.use_database,
        database_url=str(settings.database_url),
    )

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        """Хранилище открывается при старте и закрывается при остановке (ADR-0006).

        NFR-04: пул соединений — состояние, переживающее запросы; открытие
        на каждый запрос сделало бы «работу после перезапуска» медленной
        формальностью. В окружении без базы фабрика выдаёт память.
        """
        await make_store.open()
        try:
            # Хранилище входа: чтение пользователей без транзакции на запрос.
            # PostgreSQL — отдельное соединение из пула; память — один на процесс.
            if settings.use_database:
                from evenings.adapters.pool import create_pool
                from evenings.adapters.postgres_users_repository import (
                    PostgresUsersRepository,
                )

                auth_pool = await create_pool(str(settings.database_url))
                _.state.auth_store = _AuthStore(PostgresUsersRepository(auth_pool), pool=auth_pool)
            else:
                from evenings.adapters.in_memory_users_repository import (
                    InMemoryUsersRepository,
                )

                _.state.auth_store = _AuthStore(InMemoryUsersRepository())
            yield
        finally:
            pool = (
                getattr(_.state.auth_store, "pool", None)
                if hasattr(_.state, "auth_store")
                else None
            )
            if pool is not None:
                await pool.close()
            await make_store.close()

    app = FastAPI(
        title="Evenings API",
        version=settings.app_version,
        docs_url="/docs" if settings.environment == "development" else None,
        openapi_url="/openapi.json" if settings.environment == "development" else None,
        lifespan=lifespan,
    )
    app.add_middleware(BaseHTTPMiddleware, dispatch=request_context)
    register_security(app, settings)
    register_error_handlers(app)
    app.include_router(system.router)
    app.include_router(auth.router)
    app.include_router(evenings.router)
    app.include_router(registrations.router)

    app.state.make_store = make_store
    app.dependency_overrides.setdefault(get_settings, lambda: settings)

    structlog.get_logger().info(
        "service_started",
        version=settings.app_version,
        environment=settings.environment,
        port=settings.port,
    )
    return app
