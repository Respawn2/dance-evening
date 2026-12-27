// Подставные ответы сервера и заглушки маршрутизатора для компонентных тестов.
import { h } from 'vue';

const PROBLEMS = 'https://api.evenings.example/problems/';

export function jsonResponse(status, body) {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'content-type': 'application/json' },
  });
}

/** Проблема RFC 9457 в едином формате сервера. */
export function problemResponse(status, slug, extra = {}) {
  const body = {
    type: `${PROBLEMS}${slug}`,
    title: 'Заголовок проблемы',
    status,
    instance: '/v1/example',
    request_id: 'req-42',
    ...extra,
  };
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'content-type': 'application/problem+json' },
  });
}

/** Страница HTML от посредника: не JSON и не проблема. */
export function htmlResponse(status) {
  return new Response('<html><body>Bad Gateway</body></html>', {
    status,
    headers: { 'content-type': 'text/html' },
  });
}

function encode(payload) {
  return btoa(JSON.stringify(payload))
    .replaceAll('+', '-')
    .replaceAll('/', '_')
    .replaceAll('=', '');
}

/** Маркер доступа с полезной нагрузкой; подпись клиент не проверяет. */
export function accessToken(sub = 'aaaaaaaa-0000-4000-8000-000000000001', role = 'visitor') {
  return `${encode({ alg: 'HS256', typ: 'JWT' })}.${encode({ sub, role })}.signature`;
}

export const REFRESH_TOKEN = 'refresh-token-0123456789abcdef';

export function tokenPair(sub, role) {
  return { access_token: accessToken(sub, role), refresh_token: REFRESH_TOKEN, expires_in: 900 };
}

/** RouterLink без маршрутизатора: ссылка с адресом из `to`. */
export const RouterLinkStub = {
  props: { to: { type: [String, Object], required: true } },
  setup(props, { slots }) {
    return () =>
      h('a', { href: typeof props.to === 'string' ? props.to : props.to.path }, slots.default?.());
  },
};
