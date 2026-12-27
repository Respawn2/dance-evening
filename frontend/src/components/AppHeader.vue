<script setup>
// Шапка: переходы по экранам и вход/выход. Текущий раздел помечен aria-current.
import { RouterLink, useRouter } from 'vue-router';

import { useAuthStore } from '@/stores/auth.js';

const auth = useAuthStore();
const router = useRouter();

function logout() {
  auth.logout();
  router.push('/');
}
</script>

<template>
  <header class="header">
    <RouterLink class="header__brand" to="/">Вечера</RouterLink>
    <nav aria-label="Основная навигация">
      <ul class="header__nav">
        <li>
          <RouterLink exact-active-class="is-current" to="/">Афиша</RouterLink>
        </li>
        <li>
          <RouterLink active-class="is-current" to="/my">Мои записи</RouterLink>
        </li>
      </ul>
    </nav>
    <div class="header__account">
      <button v-if="auth.isLoggedIn" class="button" type="button" @click="logout">Выйти</button>
      <RouterLink v-else class="button button--primary" to="/login">Войти</RouterLink>
    </div>
  </header>
</template>
