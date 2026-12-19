# Планы запросов (шаг 10)

Объём: 50 000 вечеров, 200 000 записей (заполнено `scripts/query_plans.py`).
Индексы — миграция 0004; команды и числа — в data-notes.md.

## афиша

```text
Limit  (cost=0.29..76.75 rows=20 width=56) (actual time=0.008..0.012 rows=20 loops=1)
  Buffers: shared hit=3
  ->  Index Scan using evenings_announced_start_idx on evenings  (cost=0.29..478.16 rows=125 width=56) (actual time=0.008..0.010 rows=20 loops=1)
        Buffers: shared hit=3
Planning:
  Buffers: shared hit=29
Planning Time: 0.099 ms
Execution Time: 0.029 ms
```

## состав вечера

```text
Bitmap Heap Scan on registrations  (cost=4.48..35.33 rows=8 width=64) (actual time=0.007..0.007 rows=0 loops=1)
  Recheck Cond: ((evening_id = 'eeeeeeee-0000-4000-8000-000000000001'::uuid) AND (status = ANY ('{active,confirmed}'::text[])))
  Buffers: shared hit=3
  ->  Bitmap Index Scan on registrations_active_unique  (cost=0.00..4.48 rows=8 width=0) (actual time=0.004..0.004 rows=0 loops=1)
        Index Cond: (evening_id = 'eeeeeeee-0000-4000-8000-000000000001'::uuid)
        Buffers: shared hit=3
Planning:
  Buffers: shared hit=55
Planning Time: 0.118 ms
Execution Time: 0.017 ms
```

## мои записи

```text
Limit  (cost=0.29..71.56 rows=20 width=40) (actual time=0.007..0.012 rows=20 loops=1)
  Buffers: shared hit=4
  ->  Index Scan using registrations_user_recent_idx on registrations  (cost=0.29..2697.54 rows=757 width=40) (actual time=0.006..0.010 rows=20 loops=1)
        Index Cond: (user_id = 'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaa1'::uuid)
        Buffers: shared hit=4
Planning:
  Buffers: shared hit=8
Planning Time: 0.036 ms
Execution Time: 0.017 ms
```

## счётчик мест

```text
Aggregate  (cost=35.35..35.36 rows=1 width=8) (actual time=0.005..0.005 rows=1 loops=1)
  Buffers: shared hit=3
  ->  Bitmap Heap Scan on registrations  (cost=4.48..35.33 rows=8 width=0) (actual time=0.003..0.003 rows=0 loops=1)
        Recheck Cond: ((evening_id = 'eeeeeeee-0000-4000-8000-000000000001'::uuid) AND (status = ANY ('{active,confirmed}'::text[])))
        Buffers: shared hit=3
        ->  Bitmap Index Scan on registrations_active_unique  (cost=0.00..4.48 rows=8 width=0) (actual time=0.002..0.002 rows=0 loops=1)
              Index Cond: (evening_id = 'eeeeeeee-0000-4000-8000-000000000001'::uuid)
              Buffers: shared hit=3
Planning:
  Buffers: shared hit=3
Planning Time: 0.047 ms
Execution Time: 0.012 ms
```
