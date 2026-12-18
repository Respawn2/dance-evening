"""reviews: entity of the LR 2G data model

Revision ID: 0003
Revises: 0002
Create Date: 2026-11-26

Сущность REVIEWS модели данных ЛР 2Г; в ЛР 2Б — агрегат «Отзыв» контекста
«Отзывы и репутация». Отдельная миграция: добавление сущности в существующую
схему — новая версия цепочки со своим откатом.
"""

from alembic import op

revision = "0003"
down_revision = "0002"


def upgrade() -> None:
    op.execute("""
        CREATE TABLE reviews (
            id          uuid        PRIMARY KEY,
            evening_id  uuid        NOT NULL,
            user_id     uuid        NOT NULL,
            rating      integer     NOT NULL,
            body        text        NOT NULL,
            created_at  timestamptz NOT NULL DEFAULT now(),

            CONSTRAINT reviews_evening_fk
                FOREIGN KEY (evening_id) REFERENCES evenings(id) ON DELETE RESTRICT,
            CONSTRAINT reviews_user_fk
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE RESTRICT,

            -- И-12 из ЛР 2Б: оценка от 1 до 5
            CONSTRAINT reviews_rating_bounded  CHECK (rating BETWEEN 1 AND 5),
            -- И-13: текст от 1 до 2000 символов, не пустая строка
            CONSTRAINT reviews_body_bounded
                CHECK (length(trim(body)) > 0 AND length(body) <= 2000)
        )
    """)

    # Один отзыв от посетителя на вечер (AC-09.2: «отзыв есть» — конфликт).
    # В модели ЛР 2Г уникальность не была выражена — ошибка модели,
    # model.mmd исправлен тем же запросом на слияние (data-notes.md)
    op.execute("""
        ALTER TABLE reviews ADD CONSTRAINT reviews_one_per_user
            UNIQUE (evening_id, user_id)
    """)


def downgrade() -> None:
    op.execute("DROP TABLE reviews")
