import { mount } from '@vue/test-utils';
import { describe, expect, it } from 'vitest';

import EveningCard from '@/components/EveningCard.vue';
import { RouterLinkStub } from './helpers/fetch.js';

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

function mountCard(evening = EVENING) {
  return mount(EveningCard, {
    props: { evening },
    global: { stubs: { RouterLink: RouterLinkStub } },
  });
}

describe('EveningCard', () => {
  it('показывает категорию, название, время и место', () => {
    const wrapper = mountCard();

    expect(wrapper.get('.tag').text()).toBe('Танцевальный вечер');
    expect(wrapper.get('a').text()).toBe('Бачата в баре «Ленинград»');
    expect(wrapper.get('a').attributes('href')).toBe(`/evenings/${EVENING.id}`);
    expect(wrapper.text()).toMatch('пт, 15 ноября, 20:00–23:00');
    expect(wrapper.text()).toMatch('Бар «Ленинград»');
  });

  it('незнакомая категория не ломает карточку', () => {
    expect(
      mountCard({ ...EVENING, category: 'lecture' })
        .get('.tag')
        .text(),
    ).toBe('Вечер');
  });
});
