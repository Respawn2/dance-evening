"""initial schema

Revision ID: 0001
Revises:
Create Date: 2026-11-26

Перенос модели данных ЛР 2Г (docs/architecture/data/model.mmd) в схему
PostgreSQL. Миграция написана руками на SQL: у каждого ограничения
осмысленное имя — по имени ограничения код узнаёт, какое правило нарушено.
Расхождения с моделью перечислены в docs/architecture/data-notes.md.
"""

from alembic import op

revision = "0001"
down_revision = None


def upgrade() -> None:
    # btree_gist нужен ограничению исключения: GiST поверх uuid-равенства.
    op.execute("CREATE EXTENSION IF NOT EXISTS btree_gist")

    op.execute("""
        CREATE TABLE users (
            id          uuid        PRIMARY KEY,
            email       text        NOT NULL,
            nickname    text        NOT NULL,
            role        text        NOT NULL DEFAULT 'visitor',
            created_at  timestamptz NOT NULL DEFAULT now(),

            CONSTRAINT users_email_unique        UNIQUE (email),
            CONSTRAINT users_email_not_blank     CHECK (length(trim(email)) > 0),
            CONSTRAINT users_nickname_not_blank  CHECK (length(trim(nickname)) > 0),
            -- UserRole из глоссария ЛР 2Б: посетитель или организатор
            CONSTRAINT users_role_allowed        CHECK (role IN ('visitor', 'organizer'))
        )
    """)

    op.execute("""
        CREATE TABLE evenings (
            id                    uuid        PRIMARY KEY,
            organizer_id          uuid        NOT NULL,
            category              text        NOT NULL,
            title                 text        NOT NULL,
            venue_name            text        NOT NULL,
            venue_address         text,
            starts_at             timestamptz NOT NULL,
            ends_at               timestamptz NOT NULL,
            capacity              integer     NOT NULL,
            price_leader_rub      integer,
            price_follower_rub    integer,
            imbalance_threshold   integer,
            max_discount_percent  integer,
            status                text        NOT NULL DEFAULT 'announced',
            cancel_reason         text,
            cancelled_at          timestamptz,
            created_at            timestamptz NOT NULL DEFAULT now(),

            -- Организатор существует и не удаляется: вечера живут дольше учётных
            -- записей; удаление организатора с вечерами запрещено
            CONSTRAINT evenings_organizer_fk
                FOREIGN KEY (organizer_id) REFERENCES users(id) ON DELETE RESTRICT,

            -- И-1 из ЛР 2Б: интервал вечера положителен
            CONSTRAINT evenings_period_positive   CHECK (ends_at > starts_at),
            -- И-2: длительность от 30 минут до 12 часов (AC-03.3)
            CONSTRAINT evenings_duration_bounded  CHECK (
                ends_at - starts_at >= interval '30 minutes'
                AND ends_at - starts_at <= interval '12 hours'
            ),
            -- И-3: лимит мест положителен
            CONSTRAINT evenings_capacity_positive CHECK (capacity > 0),
            -- И-7: название и заведение непусты (NOT NULL не запрещает пустую строку)
            CONSTRAINT evenings_title_not_blank   CHECK (length(trim(title)) > 0),
            CONSTRAINT evenings_venue_not_blank   CHECK (length(trim(venue_name)) > 0),
            CONSTRAINT evenings_category_allowed  CHECK (
                category IN ('dance', 'standup', 'quiz', 'concert', 'games')
            ),
            CONSTRAINT evenings_status_allowed    CHECK (status IN ('announced', 'cancelled')),

            -- И-4: у танцевального вечера политика цен полная (AC-03.7)
            CONSTRAINT evenings_dance_price_policy CHECK (
                category <> 'dance'
                OR (
                    price_leader_rub     IS NOT NULL
                    AND price_follower_rub IS NOT NULL
                    AND imbalance_threshold IS NOT NULL
                    AND max_discount_percent IS NOT NULL
                )
            ),
            -- И-4 у остальных категорий: выравнивание цены не применяется,
            -- поля политики ролей запрещены; цена одна (AC-07.6)
            CONSTRAINT evenings_general_no_pair_policy CHECK (
                category = 'dance'
                OR (
                    price_follower_rub  IS NULL
                    AND imbalance_threshold IS NULL
                    AND max_discount_percent IS NULL
                )
            ),
            -- И-5: цены неотрицательны
            CONSTRAINT evenings_price_non_negative CHECK (
                (price_leader_rub   IS NULL OR price_leader_rub >= 0)
                AND (price_follower_rub IS NULL OR price_follower_rub >= 0)
            ),
            -- И-5: предел снижения в интервале (0, 100]
            CONSTRAINT evenings_discount_bounds  CHECK (
                max_discount_percent IS NULL OR max_discount_percent BETWEEN 1 AND 100
            ),
            -- FR-22 / И-6: у отменённого вечера есть причина и момент отмены;
            -- отменённый вечер нельзя изменить или отменить повторно —
            -- состояние, из которого нет переходов, ограничением не выразить,
            -- его проверяет агрегат
            CONSTRAINT evenings_cancelled_has_reason CHECK (
                status <> 'cancelled'
                OR (
                    cancel_reason IS NOT NULL
                    AND length(trim(cancel_reason)) > 0
                    AND cancelled_at IS NOT NULL
                )
            )
        )
    """)

    # Правило «вечера одного организатора не пересекаются» (AC-03.6).
    # В ЛР 2Б признано не инвариантом агрегата: нужны другие экземпляры.
    # База видит все строки и выражает его целиком, защищая от состязания
    # двух одновременных публикаций, которое проверка в коде не остановит.
    # Интервал полуоткрытый '[)': соприкасающиеся вечера не конфликтуют —
    # то же решение, что И-1/TimeRange (AC-03.6) в коде.
    # Частичное: отменённый вечер место во времени не занимает.
    op.execute("""
        ALTER TABLE evenings ADD CONSTRAINT evenings_no_organizer_overlap
            EXCLUDE USING gist (
                organizer_id WITH =,
                tstzrange(starts_at, ends_at, '[)') WITH &&
            ) WHERE (status = 'announced')
    """)


def downgrade() -> None:
    # Обратный порядку создания: сначала ссылающиеся таблицы.
    op.execute("DROP TABLE evenings")
    op.execute("DROP TABLE users")
    op.execute("DROP EXTENSION IF EXISTS btree_gist")
