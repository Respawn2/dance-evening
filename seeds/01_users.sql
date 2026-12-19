-- Пользователи для разработки и тестов. Идентификаторы фиксированы:
-- на них ссылаются примеры в документации, описании API и данные для тестов.
-- Пароли — только Argon2id-хешами (миграция 0007, ADR-0004); открытых
-- паролей в файлах нет, учебные пароли для локальной среды — seeds/README.md.
-- DO UPDATE вместо DO NOTHING: в базе, где пользователи уже загружены
-- без паролей, повторная загрузка дописывает хеши.
INSERT INTO users (id, email, nickname, role, password_hash) VALUES
    ('aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaa1', 'alice@example.com', 'Алиса',   'visitor',
     '$argon2id$v=19$m=65536,t=3,p=4$8RYqwOMcfXlyp9XAoiG+Zw$jbJ162Rj0IU+BKMXpiP6TlHNJVhpPodNdaPyBnbm+ZM'),
    ('aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaa2', 'bob@example.com',   'Борис',   'visitor',
     '$argon2id$v=19$m=65536,t=3,p=4$8RYqwOMcfXlyp9XAoiG+Zw$jbJ162Rj0IU+BKMXpiP6TlHNJVhpPodNdaPyBnbm+ZM'),
    ('aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaa3', 'olga@example.com',  'Ольга',   'organizer',
     '$argon2id$v=19$m=65536,t=3,p=4$GS5QIBz+ov5L2iHB1sn9Dg$Wmddpa5HLA9OLymfE1P+DQRkmUg+NT7vaHK+j01/MIo'),
    ('aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaa4', 'pavel@example.com', 'Павел',   'organizer',
     '$argon2id$v=19$m=65536,t=3,p=4$GS5QIBz+ov5L2iHB1sn9Dg$Wmddpa5HLA9OLymfE1P+DQRkmUg+NT7vaHK+j01/MIo')
ON CONFLICT (id) DO UPDATE SET password_hash = EXCLUDED.password_hash;
