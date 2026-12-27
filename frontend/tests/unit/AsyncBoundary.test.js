import { mount } from '@vue/test-utils';
import { h } from 'vue';
import { describe, expect, it } from 'vitest';

import AsyncBoundary from '@/components/AsyncBoundary.vue';
import { ApiError } from '@/api/errors.js';

const PROBLEMS = 'https://api.evenings.example/problems/';

function mountBoundary(props, slots = {}) {
  return mount(AsyncBoundary, {
    props,
    slots: { default: () => h('p', 'Данные экрана'), ...slots },
  });
}

describe('AsyncBoundary', () => {
  it('загрузка — status, данные не показываются', () => {
    const wrapper = mountBoundary({ isLoading: true });

    expect(wrapper.get('[role="status"]').text()).toBe('Загрузка…');
    expect(wrapper.text()).not.toMatch('Данные экрана');
  });

  it('отказ — alert с текстом и кодом обращения; 4xx повторять бессмысленно', () => {
    const error = new ApiError(404, { type: `${PROBLEMS}evening-not-found`, request_id: 'req-42' });
    const wrapper = mountBoundary({ error });

    const alert = wrapper.get('[role="alert"]');
    expect(alert.text()).toMatch('Вечер не найден');
    expect(alert.text()).toMatch('req-42');
    expect(wrapper.find('button').exists()).toBe(false);
    expect(wrapper.text()).not.toMatch('Данные экрана');
  });

  it('повторимый отказ предлагает повтор и сообщает о нём экрану', async () => {
    const error = new ApiError(0, { type: 'network' });
    const wrapper = mountBoundary({ error });

    await wrapper.get('button').trigger('click');

    expect(wrapper.get('[role="alert"]').text()).toMatch('Нет связи');
    expect(wrapper.emitted('retry')).toHaveLength(1);
  });

  it('пусто — сообщение и действие из слота empty', () => {
    const wrapper = mountBoundary(
      { isEmpty: true, emptyMessage: 'У вас пока нет записей.' },
      { empty: () => h('button', 'К афише') },
    );

    expect(wrapper.get('.state--empty').text()).toMatch('У вас пока нет записей.');
    expect(wrapper.get('button').text()).toBe('К афише');
    expect(wrapper.find('[role="alert"]').exists()).toBe(false);
  });

  it('данные — содержимое по умолчанию без состояний', () => {
    const wrapper = mountBoundary({});

    expect(wrapper.get('p').text()).toBe('Данные экрана');
    expect(wrapper.find('.state').exists()).toBe(false);
  });
});
