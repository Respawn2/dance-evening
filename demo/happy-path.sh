#!/usr/bin/env bash
# Счастливый сценарий СРС: видео для приёмки (критерий — happy path).
# Полный цикл продукта за ~60 секунд: вход организатора → создание вечера
# → публикация в афише → вход посетителя → запись на вечер с ключом
# идемпотентности → состав «Кто идёт» → отмена своей записи.
#
# Использование: bash demo/happy-path.sh [BASE_URL]
# Пароли разработки: seeds/README.md

set -euo pipefail

BASE="${1:-http://localhost:8080}"
step() { printf '\n\033[1;36m=== %s ===\033[0m\n' "$*"; }
say()  { printf '\033[1;33m>> %s\033[0m\n' "$*"; }
field() { python3 -c "import sys, json; d = json.load(sys.stdin); print(d$1)" 2>/dev/null; }

step "0. Здоровье сервиса"
HEALTH=$(curl -sf "$BASE/health")
echo "$HEALTH"
echo "$HEALTH" | grep -q '"ok"' || { echo "сервис не поднят: $BASE"; exit 1; }

step "1. Вход организатора (Ольга, Argon2id)"
ORG_TOKEN=$(curl -sf -X POST "$BASE/v1/auth/token" \
  -H 'Content-Type: application/json' \
  -d '{"email":"olga@example.com","password":"organizer-pass-2026"}' | field "['access_token']")
echo "маркер организатора: ${ORG_TOKEN:0:24}…"

step "2. Создание вечера (FR-03, право организатора)"
# Дата в будущем, уникальная на прогон: повторный запуск (или перезапись
# видео) не упирается в evenings_no_organizer_overlap
DEMO_DATE=$(date -u -d "+1 year +$((RANDOM % 200)) days" +%Y-%m-%d)
BODY=$(printf '{"category":"dance","title":"Сальса-вечеринка «Куба»","venue_name":"Бар «Ленинград»","starts_at":"%sT17:00:00Z","ends_at":"%sT20:00:00Z","capacity":30,"price_leader_rub":700,"price_follower_rub":500}' "$DEMO_DATE" "$DEMO_DATE")
EVENING=$(curl -sf -X POST "$BASE/v1/evenings" \
  -H "Authorization: Bearer $ORG_TOKEN" -H 'Content-Type: application/json' \
  -d "$BODY")
EVENING_ID=$(echo "$EVENING" | field "['id']")
echo "вечер создан: $EVENING_ID ($(echo "$EVENING" | field "['title']"))"

step "3. Публикация в афише (FR-01, без маркера)"
curl -sf "$BASE/v1/evenings?category=dance" | field "['items']" | head -c 40 >/dev/null
curl -s "$BASE/v1/evenings?category=dance" | python3 -c "
import sys, json
for i in json.load(sys.stdin)['items']:
    print(' -', i['title'], '|', i['starts_at'][:16], '| лидер', i['price_leader_rub'], '₽')
"

step "4. Вход посетителя (Алиса)"
USER_TOKEN=$(curl -sf -X POST "$BASE/v1/auth/token" \
  -H 'Content-Type: application/json' \
  -d '{"email":"alice@example.com","password":"dance-evening-2026"}' | field "['access_token']")
echo "маркер посетителя: ${USER_TOKEN:0:24}…"

step "5. Запись на вечер (FR-04, Idempotency-Key)"
REG=$(curl -s -X POST "$BASE/v1/evenings/$EVENING_ID/registrations" \
  -H "Authorization: Bearer $USER_TOKEN" \
  -H 'Content-Type: application/json' \
  -H 'Idempotency-Key: demo-2026-12-18-alice' \
  -d '{"dance_role": "follower"}')
REG_ID=$(echo "$REG" | field "['id']")
echo "запись создана: $REG_ID, статус: $(echo "$REG" | field "['status']")"

say "повтор того же запроса с тем же ключом — идемпотентность"
REPLAY=$(curl -s -X POST "$BASE/v1/evenings/$EVENING_ID/registrations" \
  -H "Authorization: Bearer $USER_TOKEN" \
  -H 'Content-Type: application/json' \
  -H 'Idempotency-Key: demo-2026-12-18-alice' \
  -d '{"dance_role": "follower"}')
echo "повтор: та же запись ($([ "$(echo "$REPLAY" | field "['id']")" = "$REG_ID" ] && echo да || echo НЕТ))"

step "6. Состав «Кто идёт» (FR-06, публичный)"
curl -s "$BASE/v1/evenings/$EVENING_ID/attendance" | python3 -c "
import sys, json
d = json.load(sys.stdin)
print('лидеры/ведомые/всего:', d['counts']['leaders'], '/', d['counts']['followers'], '/', d['counts']['total'])
for p in d['participants']:
    print(' -', p['nickname'], '|', p['dance_role'])
"

step "7. Отмена своей записи (FR-05)"
CANCELLED=$(curl -s -X POST "$BASE/v1/registrations/$REG_ID/cancellation" \
  -H "Authorization: Bearer $USER_TOKEN" -H 'Content-Type: application/json' -d '{}')
echo "статус записи: $(echo "$CANCELLED" | field "['status']")"

say "повторная отмена — недопустимый переход состояний"
curl -s -X POST "$BASE/v1/registrations/$REG_ID/cancellation" \
  -H "Authorization: Bearer $USER_TOKEN" -H 'Content-Type: application/json' -d '{}' \
  -o /dev/null -w 'HTTP %{http_code} (ожидание 409 — запись уже прекращена)\n'

step "8. Ошибки в едином формате (RFC 9457)"
curl -s "$BASE/v1/evenings/00000000-0000-4000-8000-000000000000" | python3 -c "
import sys, json
d = json.load(sys.stdin)
print('404:', d['type'].rsplit('/', 1)[-1], '| request_id:', d['request_id'][:13] + '…')
"
curl -s -X POST "$BASE/v1/evenings/$EVENING_ID/registrations" \
  -H 'Content-Type: application/json' -d '{"dance_role":"follower"}' \
  -o /dev/null -w 'без маркера: HTTP %{http_code} (ожидание 401)\n'

step "Готово: счастливый сценарий пройден"
echo "Что показать в видео дополнительно (по желанию):"
echo " - uv run pytest tests/unit tests/contract  # 81 тест < 1 c"
echo " - git log --oneline | head -9             # история по лабораторным"
echo " - .github/workflows/checks.yml            # конвейер"
