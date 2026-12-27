"""Application settings loaded from the environment."""

from functools import lru_cache
from typing import Literal

from pydantic import AmqpDsn, Field, PostgresDsn, RedisDsn, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

LogLevel = Literal["debug", "info", "warning", "error"]
Environment = Literal["development", "test", "production"]


class Settings(BaseSettings):
    """Runtime configuration.

    Values come from environment variables; a local .env file is read
    for convenience during development. Unknown keys in that file are
    rejected so that a typo does not pass silently.
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="forbid",
        case_sensitive=False,
    )

    port: int = Field(default=8080, ge=1, le=65535)
    log_level: LogLevel = "info"
    environment: Environment = "development"
    app_version: str = "0.0.0-dev"

    database_url: PostgresDsn

    cors_allowed_origins: list[str] = Field(
        default=["http://localhost:5173"],  # клиент ЛР 8 (Vite)
        description="Источники, которым разрешён обмен с учётными данными",
    )

    jwt_secret: SecretStr = Field(
        default=SecretStr("dev-only-secret-change-me"),
        description="Секрет подписи маркеров HS256; в разработке — по умолчанию",
    )

    use_database: bool = Field(
        default=True,
        description=(
            "Собирать ли хранилище на PostgreSQL (ЛР 4А). "
            "False — хранилище в памяти: быстрые тесты и запуск без базы; "
            "NFR-04 в этом режиме не выполняется и не проверяется"
        ),
    )

    # ЛР 6А: адреса брокера и кеша — обязательные настройки без значений
    # по умолчанию, по той же причине, что DATABASE_URL в ЛР 3А: неверный
    # адрес должен остановить запуск, а не всплыть посреди работы.
    broker_url: AmqpDsn
    cache_url: RedisDsn

    # Почта — несущественная зависимость, пользуется только обработчик.
    # Значения по умолчанию — решение, а не небрежность: ошибка в адресе
    # не мешает запуску ни api, ни worker; она проявится временным отказом
    # отправки, повторами и очередью отказов (шаг 7) — ровно тем
    # поведением, которое строит эта работа
    smtp_host: str = "mailpit"
    smtp_port: int = Field(default=1025, ge=1, le=65535)

    notification_max_attempts: int = Field(default=3, ge=1, le=10)
    attendance_cache_ttl_seconds: int = Field(default=5, ge=0, le=300)
    processed_events_ttl_hours: int = Field(default=24, ge=1, le=168)
    processing_lease_seconds: int = Field(default=60, ge=10, le=600)


@lru_cache
def get_settings() -> Settings:
    """Return the process-wide settings, built once."""
    return Settings()  # type: ignore[call-arg]
