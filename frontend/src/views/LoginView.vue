<script setup>
// Вход по почте и паролю; после входа — возврат на экран, откуда пришли.
import { computed, ref } from 'vue';
import { useRoute, useRouter } from 'vue-router';

import { useAuthStore } from '@/stores/auth.js';

const route = useRoute();
const router = useRouter();
const auth = useAuthStore();

const email = ref('');
const password = ref('');
const submitting = ref(false);
/** ApiError последней попытки. */
const error = ref(null);

// Одна фраза на любую неудачу: разный текст помог бы перебирать почты
const message = computed(() =>
  error.value?.status === 401 ? 'Почта или пароль неверны.' : error.value?.userMessage,
);

// Возврат только внутрь приложения: адрес без начального «/» или «//host» не принимается
function redirectTarget() {
  const target = route.query.redirect;
  return typeof target === 'string' && target.startsWith('/') && !target.startsWith('//')
    ? target
    : '/';
}

async function submit() {
  error.value = null;
  submitting.value = true;
  try {
    await auth.login(email.value, password.value);
    await router.replace(redirectTarget());
  } catch (caught) {
    error.value = caught;
  } finally {
    submitting.value = false;
  }
}
</script>

<template>
  <section class="page page--narrow">
    <h1>Вход</h1>
    <p class="hint">Для посетителей и организаторов вечеров</p>

    <form class="form" novalidate @submit.prevent="submit">
      <div class="form__group">
        <label for="email">Электронная почта</label>
        <input id="email" v-model="email" autocomplete="email" name="email" required type="email" />
      </div>
      <div class="form__group">
        <label for="password">Пароль</label>
        <input
          id="password"
          v-model="password"
          autocomplete="current-password"
          name="password"
          required
          type="password"
        />
      </div>
      <p v-if="message" class="alert" role="alert">{{ message }}</p>
      <button class="button button--primary" :disabled="submitting" type="submit">
        {{ submitting ? 'Входим…' : 'Войти' }}
      </button>
    </form>
  </section>
</template>
