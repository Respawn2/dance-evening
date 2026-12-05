-- Пользователи для разработки и тестов. Идентификаторы фиксированы:
-- на них ссылаются примеры в документации, описании API и данные для тестов.
-- Хеши паролей появляются в ЛР 4Б (миграция 0007); открытых паролей нет нигде.
INSERT INTO users (id, email, nickname, role) VALUES
    ('aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaa1', 'alice@example.com', 'Алиса',   'visitor'),
    ('aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaa2', 'bob@example.com',   'Борис',   'visitor'),
    ('aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaa3', 'olga@example.com',  'Ольга',   'organizer'),
    ('aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaa4', 'pavel@example.com', 'Павел',   'organizer')
ON CONFLICT (id) DO NOTHING;
