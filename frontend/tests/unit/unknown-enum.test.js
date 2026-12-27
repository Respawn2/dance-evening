// Неизвестное значение расширяемого перечисления не ломает клиент.
//
// Путь проверяется целиком: сначала ответ проходит проверку по схеме
// (enum у расширяемых перечислений снят при порождении схем), затем
// отрисовывается запасной подписью. Карточка, нарисованная напрямую
// без проверки, такой тест не доказывает.
import { flushPromises, mount } from '@vue/test-utils';
import { describe, expect, it, vi } from 'vitest';

import { fetchMyRegistrations } from '@/api/registrations.js';
import { schemas } from '@/api/schemas.js';
import { validateResponse } from '@/api/validate.js';
import EveningCard from '@/components/EveningCard.vue';
import MyRegistrationsView from '@/views/MyRegistrationsView.vue';
import { RouterLinkStub } from './helpers/fetch.js';

vi.mock('@/api/registrations.js', () => ({
  fetchMyRegistrations: vi.fn(),
  cancelRegistration: vi.fn(),
}));

const EVENING = {
  id: 'eeeeeeee-0000-4000-8000-000000000001',
  category: 'dance',
  title: 'Бачата в баре «Ленинград»',
  venue_name: 'Бар «Ленинград»',
  starts_at: '2030-11-15T20:00:00+00:00',
  ends_at: '2030-11-15T23:00:00+00:00',
  status: 'announced',
  price_leader_rub: 700,
  price_follower_rub: 500,
};

const REGISTRATION = {
  id: 'bbbbbbbb-0000-4000-8000-000000000001',
  evening_id: 'eeeeeeee-0000-4000-8000-000000000002',
  user_id: 'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaa1',
  dance_role: null,
  status: 'active',
  evening_title: 'Квиз-вечер: музыка 90-х',
  evening_starts_at: '2030-11-18T19:00:00+00:00',
};

const stubs = { RouterLink: RouterLinkStub };

async function mountMyRegistrations(registration) {
  // Тело проходит схему так же, как в request(): незнакомое состояние не отвергается
  const body = validateResponse('RegistrationsPage', { items: [registration] });
  vi.mocked(fetchMyRegistrations).mockResolvedValue(body);
  const wrapper = mount(MyRegistrationsView, { global: { stubs } });
  await flushPromises();
  return wrapper;
}

describe('неизвестное значение перечисления', () => {
  it('у расширяемых перечислений в порождённых схемах нет enum', () => {
    expect(schemas.EveningSummary.properties.category.enum).toBeUndefined();
    expect(schemas.EveningSummary.properties.status.enum).toBeUndefined();
    expect(schemas.RegistrationResponse.properties.status.enum).toBeUndefined();
    // Роль в паре — закрытый словарь: неизвестное значение остаётся ошибкой контракта
    expect(schemas.RegistrationResponse.properties.dance_role.enum).toEqual([
      'leader',
      'follower',
      null,
    ]);
  });

  it('афиша с новой категорией проходит по схеме и рисуется общей подписью', () => {
    const page = validateResponse('EveningsPage', {
      items: [{ ...EVENING, category: 'masterclass', status: 'postponed' }],
    });
    const wrapper = mount(EveningCard, { props: { evening: page.items[0] }, global: { stubs } });

    expect(wrapper.get('.tag').text()).toBe('Вечер');
    expect(wrapper.get('a').text()).toBe('Бачата в баре «Ленинград»');
  });

  it('запись в неизвестном состоянии показывается без отмены', async () => {
    const wrapper = await mountMyRegistrations({ ...REGISTRATION, status: 'waitlisted' });
    const item = wrapper.get('li');

    expect(item.get('a').text()).toBe('Квиз-вечер: музыка 90-х');
    // Незнакомое состояние показано как есть: значение понятнее, чем «неизвестно»
    expect(item.get('.tag').text()).toBe('waitlisted');
    expect(item.find('button').exists()).toBe(false);
  });

  it('запись в известном действующем состоянии показывается с отменой', async () => {
    const wrapper = await mountMyRegistrations(REGISTRATION);

    expect(wrapper.get('.tag').text()).toBe('Действует');
    expect(wrapper.get('button').text()).toBe('Отменить');
  });
});
