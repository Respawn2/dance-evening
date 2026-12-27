// Маршруты экранов и защита «Моих записей» входом.
import { createRouter, createWebHistory } from 'vue-router';

import { useAuthStore } from '@/stores/auth.js';

const routes = [
  {
    path: '/',
    name: 'affiche',
    component: () => import('@/views/AfficheView.vue'),
    meta: { title: 'Афиша' },
  },
  {
    path: '/evenings/:id',
    name: 'evening',
    component: () => import('@/views/EveningView.vue'),
    meta: { title: 'Вечер' },
  },
  {
    path: '/login',
    name: 'login',
    component: () => import('@/views/LoginView.vue'),
    meta: { title: 'Вход' },
  },
  {
    path: '/my',
    name: 'my-registrations',
    component: () => import('@/views/MyRegistrationsView.vue'),
    meta: { requiresAuth: true, title: 'Мои записи' },
  },
  {
    path: '/:pathMatch(.*)*',
    name: 'not-found',
    component: () => import('@/views/NotFoundView.vue'),
    meta: { title: 'Страница не найдена' },
  },
];

export const router = createRouter({
  history: createWebHistory(),
  routes,
  scrollBehavior: () => ({ top: 0 }),
});

// Не вошедшего отправляем на вход с возвратом к задуманному экрану
router.beforeEach((to) => {
  if (to.meta.requiresAuth && !useAuthStore().isLoggedIn) {
    return { name: 'login', query: { redirect: to.fullPath } };
  }
  return true;
});

router.afterEach((to) => {
  document.title = to.meta.title ? `${to.meta.title} — Вечера` : 'Вечера';
});
