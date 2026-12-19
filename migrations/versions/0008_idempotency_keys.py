"""ЛР 4Б: миграция 0008 — ключи идемпотентности.

Один ключ — одна операция: повтор запроса с тем же ключом и телом
возвращает ту же запись; с другим телом — 422. Срок хранения ключей
(например, 24 часа) чистит задание из ЛР 6Б.
"""

from alembic import op

revision = "0008"
down_revision = "0007"


def upgrade() -> None:
    op.execute("""
        CREATE TABLE idempotency_keys (
            key         text        PRIMARY KEY,
            user_id      uuid        NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            request_body_hash text   NOT NULL,
            response_body    text,
            created_at  timestamptz NOT NULL DEFAULT now(),
            CONSTRAINT idempotency_keys_body_hash_not_blank
                CHECK (length(request_body_hash) > 0)
        )
    """)
    op.execute(
        "COMMENT ON TABLE idempotency_keys IS "
        "'Повтор ключа идемпотентности: тот же ответ, что и первый раз'"
    )


def downgrade() -> None:
    op.execute("DROP TABLE idempotency_keys")
