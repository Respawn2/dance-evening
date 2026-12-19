"""ЛР 4Б: миграция 0007 — хеш пароля пользователя (Argon2id).

Ограничение users_password_is_argon2id — эшелонированная защита: база
не примет открытый пароль, даже если какой-то путь записи его пошлёт.
"""

from alembic import op

revision = "0007"
down_revision = "0006"


def upgrade() -> None:
    op.execute("ALTER TABLE users ADD COLUMN password_hash text")
    op.execute("""
        ALTER TABLE users ADD CONSTRAINT users_password_is_argon2id
            CHECK (password_hash IS NULL OR password_hash LIKE '$argon2id$%')
    """)
    op.execute(
        "COMMENT ON COLUMN users.password_hash IS "
        "'Argon2id-хеш; NULL — пароль не задан, вход невозможен'"
    )


def downgrade() -> None:
    op.execute("ALTER TABLE users DROP CONSTRAINT users_password_is_argon2id")
    op.execute("ALTER TABLE users DROP COLUMN password_hash")
