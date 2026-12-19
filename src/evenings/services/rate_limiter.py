"""ЛР 4Б: ограничение частоты выдачи маркеров — защита от подбора.

Полная реализация с разделяемым хранилищем — ЛР 7; здесь счётчик в памяти
процесса: для одного процесса предел работает, для нескольких — нет
(зафиксировано в известных ограничениях 0.10.0).
"""

import time

from evenings.domain.errors import RateLimitExceeded


class RateLimiter:
    """Счётчик попыток по ключу за скользящее окно."""

    def __init__(self) -> None:
        self._attempts: dict[str, list[float]] = {}

    def check(self, key: str, limit: int, window_seconds: int) -> int:
        """Проверить и учесть попытку; возврат — секунд до разрешения."""
        now = time.monotonic()
        window = [t for t in self._attempts.get(key, []) if now - t < window_seconds]
        if len(window) >= limit:
            self._attempts[key] = window
            retry_after = max(1, window_seconds - int(now - window[0]))
            raise RateLimitExceeded(f"превышен предел частоты; подождите {retry_after} с")
        window.append(now)
        self._attempts[key] = window
        return 0
