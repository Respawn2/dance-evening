-- Вечера для разработки и тестов. Идентификаторы фиксированы: на них
-- ссылаются примеры описания API, данные для тестов и проверка «на чужого
-- клиента». Даты — далеко в будущем, чтобы примеры не устаревали; событие
-- «вечер начался» в тестах задаётся подставными часами, а не датой в данных.
INSERT INTO evenings (
    id, organizer_id, category, title, venue_name, venue_address,
    starts_at, ends_at, capacity,
    price_leader_rub, price_follower_rub, imbalance_threshold, max_discount_percent,
    status
) VALUES
    -- Танцевальный вечер с полной политикой цен: основной пример AC-04, AC-07
    ('eeeeeeee-0000-4000-8000-000000000001',
     'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaa1', 'dance',
     'Бачата в баре «Ленинград»', 'Бар «Ленинград»', 'Ленина, 12',
     '2030-11-15T20:00:00+00:00', '2030-11-15T23:00:00+00:00', 40,
     700, 500, 5, 50,
     'announced'),
    -- Нетанцевальный вечер: цена одна, поля парной политики запрещены (И-4)
    ('eeeeeeee-0000-4000-8000-000000000002',
     'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaa1', 'quiz',
     'Квиз-вечер: музыка 90-х', 'Антикафе «Точка»', 'Мира, 3',
     '2030-11-18T19:00:00+00:00', '2030-11-18T22:00:00+00:00', 10,
     500, NULL, NULL, NULL,
     'announced')
ON CONFLICT (id) DO NOTHING;

-- Отменённый вечер: в афише не виден (AC-01.5), место во времени не занимает.
-- Вставляется со статусом announced — ограничение evenings_cancelled_has_reason
-- не допускает строку с cancelled без причины, а причина появляется только
-- вместе со статусом в одном UPDATE
INSERT INTO evenings (
    id, organizer_id, category, title, venue_name, venue_address,
    starts_at, ends_at, capacity,
    price_leader_rub, price_follower_rub, imbalance_threshold, max_discount_percent,
    status
)
VALUES
    ('eeeeeeee-0000-4000-8000-000000000003',
     'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaa2', 'dance',
     'Сальса: открытый урок', 'Студия «Грация»', 'Кирова, 77',
     '2030-11-20T20:00:00+00:00', '2030-11-20T23:00:00+00:00', 10,
     400, 300, 3, 30,
     'announced')
ON CONFLICT (id) DO NOTHING;

UPDATE evenings
   SET status = 'cancelled',
       cancel_reason = 'Площадка закрыта на ремонт',
       cancelled_at = now()
 WHERE id = 'eeeeeeee-0000-4000-8000-000000000003'
   AND status = 'announced';
