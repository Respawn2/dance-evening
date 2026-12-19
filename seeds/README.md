# Пароли локальной среды

Учебные пароли для разработки и тестов. Только локально; в продакшене
пароли задаются при регистрации (ЛР 8) и нигде не пишутся открытым текстом.

| Пользователь | Почта | Пароль | Роль |
| --- | --- | --- | --- |
| Алиса | <alice@example.com> | dance-evening-2026 | visitor |
| Борис | <bob@example.com> | dance-evening-2026 | visitor |
| Ольга | <olga@example.com> | organizer-pass-2026 | organizer |
| Павел | <pavel@example.com> | organizer-pass-2026 | organizer |

Хеши вычислены командой:

```bash
uv run python -c "from argon2 import PasswordHasher; print(PasswordHasher().hash(input()))"
```
