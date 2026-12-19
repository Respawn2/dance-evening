"""Application settings loaded from the environment."""

from functools import lru_cache
from typing import Literal

from pydantic import Field, PostgresDsn, SecretStr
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


@lru_cache
def get_settings() -> Settings:
    """Return the process-wide settings, built once."""
    return Settings()  # type: ignore[call-arg]
