"""Интерфейс кеша (ЛР 6А, шаг 2).

Кеш — копии данных базы. Отказ — промах, никогда не ошибка запроса:
у чтения есть безопасный запасной путь (база).
"""

from typing import Any, Protocol


class Cache(Protocol):
    async def get(self, key: str) -> Any | None: ...

    async def set(self, key: str, value: Any, ttl: int) -> None: ...

    async def delete(self, *keys: str) -> None: ...
