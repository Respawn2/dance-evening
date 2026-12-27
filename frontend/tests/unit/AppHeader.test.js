import { mount } from '@vue/test-utils';
import { createPinia, setActivePinia } from 'pinia';
import { createMemoryHistory, createRouter } from 'vue-router';
import { beforeEach, describe, expect, it } from 'vitest';

import AppHeader from '@/components/AppHeader.vue';
import { useAuthStore } from '@/stores/auth.js';
import { REFRESH_TOKEN } from './helpers/fetch.js';

const Empty = { render: () => null };

function mountHeader() {
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: '/', component: Empty },
      { path: '/my', component: Empty },
      { path: '/login', component: Empty },
    ],
  });
  return mount(AppHeader, { global: { plugins: [router] } });
}

describe('AppHeader', () => {
  beforeEach(() => {
    setActivePinia(createPinia());
    localStorage.clear();
  });

  it('до входа предлагает войти и показывает разделы', () => {
    const wrapper = mountHeader();

    expect(wrapper.get('a[href="/login"]').text()).toBe('Войти');
    expect(wrapper.get('a[href="/my"]').text()).toBe('Мои записи');
    expect(wrapper.find('button').exists()).toBe(false);
  });

  it('после входа предлагает выйти и удаляет маркеры', async () => {
    localStorage.setItem('evenings.refresh', REFRESH_TOKEN);
    const wrapper = mountHeader();
    const auth = useAuthStore();

    expect(wrapper.get('button').text()).toBe('Выйти');
    expect(wrapper.find('a[href="/login"]').exists()).toBe(false);

    await wrapper.get('button').trigger('click');

    expect(auth.isLoggedIn).toBe(false);
    expect(localStorage.getItem('evenings.refresh')).toBeNull();
  });

  it('текущий раздел помечен aria-current', async () => {
    const wrapper = mountHeader();

    await wrapper.vm.$router.push('/my');
    await wrapper.vm.$nextTick();

    expect(wrapper.get('nav a[href="/my"]').classes()).toContain('is-current');
    expect(wrapper.get('nav a[href="/"]').classes()).not.toContain('is-current');
  });
});
