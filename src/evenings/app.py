"""Application factory."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import structlog
from fastapi import FastAPI
from starlette.middleware.base import BaseHTTPMiddleware

from evenings.api import registrations, system
from evenings.api.dependencies import store_factory
from evenings.api.middleware import request_context
from evenings.config import Settings, get_settings
from evenings.logging import configure_logging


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
            yield
        finally:
            await make_store.close()

    app = FastAPI(
        title="Evenings API",
        version=settings.app_version,
        docs_url="/docs",
        openapi_url="/openapi.json",
        lifespan=lifespan,
    )
    app.add_middleware(BaseHTTPMiddleware, dispatch=request_context)
    app.include_router(system.router)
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
