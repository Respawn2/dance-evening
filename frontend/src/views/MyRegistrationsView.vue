<script setup>
// Мои записи: список с состояниями и отменой действующей записи.
import { computed, ref } from 'vue';

import { cancelRegistration, fetchMyRegistrations } from '@/api/registrations.js';
import AsyncBoundary from '@/components/AsyncBoundary.vue';
import { useAsyncState } from '@/composables/useAsyncState.js';
import { formatStart } from '@/utils/dates.js';
import { isLiveRegistration, registrationStatusLabel, roleLabel } from '@/utils/labels.js';

const { data, error, isLoading, run } = useAsyncState(() => fetchMyRegistrations());
const isEmpty = computed(() => data.value?.items.length === 0);

const notice = ref('');
/** ApiError последней отмены. */
const cancelError = ref(null);
const cancellingId = ref(null);

async function cancel(registration) {
  cancelError.value = null;
  notice.value = '';
  cancellingId.value = registration.id;
  try {
    await cancelRegistration(registration.id);
    notice.value = `Запись отменена: ${registration.evening_title ?? 'вечер'}.`;
  } catch (caught) {
    cancelError.value = caught;
  } finally {
    cancellingId.value = null;
    // Список обновляется и после отказа: запись могла быть прекращена ранее
    await run();
  }
}

// Первая загрузка при открытии экрана
run();
</script>

<template>
  <section class="page">
    <h1>Мои записи</h1>

    <p v-if="cancelError" class="alert" role="alert">
      {{ cancelError.userMessage }}
    </p>
    <p v-if="notice" class="notice" role="status">{{ notice }}</p>

    <AsyncBoundary
      :error="error"
      :is-loading="isLoading"
      :is-empty="isEmpty"
      empty-message="У вас пока нет записей."
      @retry="run"
    >
      <template #empty>
        <RouterLink class="button" to="/">К афише</RouterLink>
      </template>

      <ul class="cards">
        <li v-for="item in data?.items ?? []" :key="item.id" class="card registration">
          <h2 class="registration__title">
            <RouterLink :to="`/evenings/${item.evening_id}`">
              {{ item.evening_title ?? 'Вечер' }}
            </RouterLink>
          </h2>
          <p v-if="item.evening_starts_at" class="registration__when">
            {{ formatStart(item.evening_starts_at) }}
          </p>
          <p class="registration__status">
            <span class="tag">{{ registrationStatusLabel(item.status) }}</span>
            <span v-if="item.dance_role"> — {{ roleLabel(item.dance_role) }}</span>
          </p>
          <button
            v-if="isLiveRegistration(item.status)"
            class="button"
            :disabled="cancellingId === item.id"
            type="button"
            @click="cancel(item)"
          >
            {{ cancellingId === item.id ? 'Отменяем…' : 'Отменить' }}
          </button>
        </li>
      </ul>
    </AsyncBoundary>
  </section>
</template>
