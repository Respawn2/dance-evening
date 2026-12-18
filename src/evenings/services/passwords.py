"""ЛР 4Б: хеши паролей Argon2id (ADR-0004).

Открытый пароль не хранится и не пишется в журнал ни в каком виде.
Проверка идёт за постоянное время; для несуществующего пользователя
считается фиктивный хеш — обе ветки «пользователя нет» и «пароль неверен»
стоят одинаково, чтобы перебором нельзя было отличить их по времени.
"""

import contextlib

from argon2 import PasswordHasher
from argon2.exceptions import VerificationError

_hasher = PasswordHasher()

# Фиктивный хеш: проверка несуществующего пользователя вычисляет Argon2id
# против этого хеша, поэтому ветви стоят одинаково (4Б.2.9).
_DUMMY_HASH = _hasher.hash("dummy password for timing")


def hash_password(password: str) -> str:
    """Хеш для хранения: Argon2id, соль и параметры внутри строки."""
    return _hasher.hash(password)


def verify_password(stored_hash: str | None, password: str) -> bool:
    """Проверка пароля против хеша; None — фиктивная проверка, False."""
    if stored_hash is None:
        with contextlib.suppress(VerificationError):
            _hasher.verify(_DUMMY_HASH, password)  # равная стоимость ветвей
        return False
    try:
        return _hasher.verify(stored_hash, password)
    except VerificationError:  # неверный пароль — не исключительная ситуация
        return False
