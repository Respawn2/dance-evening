# ───────── Stage 1: build ─────────
FROM ghcr.io/astral-sh/uv:python3.13-bookworm-slim AS builder

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never

WORKDIR /app

# Зависимости — отдельным слоем, до копирования кода: слой
# переиспользуется, пока pyproject.toml и uv.lock не изменились
COPY pyproject.toml uv.lock ./
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen --no-dev --no-install-project

COPY src/ ./src/
COPY README.md ./
RUN uv sync --frozen --no-dev

# ───────── Stage 2: runtime ─────────
FROM python:3.13-slim-bookworm AS runtime

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PATH="/app/.venv/bin:$PATH"

# Непривилегированный пользователь создаётся до копирования: владелец
# задаётся сразу, без отдельного слоя chown -R
RUN groupadd --gid 10001 appuser \
    && useradd --uid 10001 --gid appuser --create-home --shell /usr/sbin/nologin appuser

WORKDIR /app

# Из сборочного этапа приходят только окружение и код; uv и кеш остаются там
COPY --from=builder --chown=appuser:appuser /app/.venv /app/.venv

# Миграции едут с образом: развёртывание выполняет
# `alembic upgrade head` именно из этого образа (шаги 6 и 9)
COPY --chown=appuser:appuser alembic.ini ./
COPY --chown=appuser:appuser migrations/ ./migrations/

COPY --from=builder --chown=appuser:appuser /app/src /app/src

USER appuser

# Версия вшита при сборке: sha-<7 hex>. compose.prod.yaml её не перекрывает,
# и /version показывает то, что реально внутри запущенного образа
ARG APP_VERSION=0.0.0-dev
ENV APP_VERSION=$APP_VERSION

EXPOSE 8080

# Без дополнительных программ: проверка чистой stdlib
HEALTHCHECK --interval=10s --timeout=3s --start-period=15s --retries=3 \
    CMD python -c "import urllib.request,sys; \
sys.exit(0 if urllib.request.urlopen('http://localhost:8080/health', timeout=2).status==200 else 1)"

CMD ["python", "-m", "evenings"]
