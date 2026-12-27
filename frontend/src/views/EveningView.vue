<script setup>
// Страница вечера: условия, состав «Кто идёт» и запись.
//
// Афиша, вечер и состав публичны; «мои записи» подгружаются только для
// вошедшего, и их отказ (устаревший маркер) не прячет сам вечер.
import { computed, watch } from 'vue';
import { useRoute } from 'vue-router';

import { ApiError } from '@/api/errors.js';
import { fetchAttendance, fetchEvening } from '@/api/evenings.js';
import { fetchMyRegistrations } from '@/api/registrations.js';
import AsyncBoundary from '@/components/AsyncBoundary.vue';
import RegistrationForm from '@/components/RegistrationForm.vue';
import { useAsyncState } from '@/composables/useAsyncState.js';
import { useAuthStore } from '@/stores/auth.js';
import { formatInterval, formatPrice, hasStarted } from '@/utils/dates.js';
import {
  categoryLabel,
  eveningStatusLabel,
  isLiveRegistration,
  roleLabel,
} from '@/utils/labels.js';

const route = useRoute();
const auth = useAuthStore();
const eveningId = computed(() => String(route.params.id));

const { data, error, isLoading, run } = useAsyncState(loadPage);

const evening = computed(() => data.value?.evening ?? null);
const attendance = computed(() => data.value?.attendance ?? null);
/** Действующая запись пользователя на этот вечер. */
const registration = computed(
  () =>
    (data.value?.registrations ?? []).find(
      (item) => item.evening_id === eveningId.value && isLiveRegistration(item.status),
    ) ?? null,
);
/** Строка-подтверждение собирается в сценарии: в шаблоне переносы строк дали бы лишние пробелы. */
const registrationNotice = computed(() => {
  const role = registration.value?.dance_role;
  return `Вы записаны на этот вечер${role ? `, роль — ${roleLabel(role)}` : ''}.`;
});
const placesLeft = computed(() =>
  evening.value ? evening.value.capacity - (attendance.value?.counts.total ?? 0) : 0,
);
const samePrice = computed(
  () =>
    evening.value !== null && evening.value.price_leader_rub === evening.value.price_follower_rub,
);
const isCancelled = computed(() => evening.value?.status === 'cancelled');
const isStarted = computed(() => evening.value !== null && hasStarted(evening.value.starts_at));

watch(eveningId, () => run(), { immediate: true });

async function loadPage() {
  const [page, composition] = await Promise.all([
    fetchEvening(eveningId.value),
    fetchAttendance(eveningId.value),
  ]);
  return {
    evening: page,
    attendance: composition,
    registrations: await myRegistrationsOrNone(),
  };
}

async function myRegistrationsOrNone() {
  if (!auth.isLoggedIn) {
    return [];
  }
  try {
    return (await fetchMyRegistrations()).items;
  } catch (caught) {
    // Сервер отверг маркер и клиент вышел: вечер остаётся доступным
    if (caught instanceof ApiError && caught.status === 401) {
      return [];
    }
    throw caught;
  }
}
</script>

<template>
  <section class="page">
    <AsyncBoundary :error="error" :is-loading="isLoading" @retry="run">
      <template #error>
        <RouterLink class="button" to="/">К афише</RouterLink>
      </template>

      <article v-if="evening">
        <p class="evening__meta">
          <span class="tag">{{ categoryLabel(evening.category) }}</span>
          <span v-if="isCancelled" class="tag tag--danger">{{
            eveningStatusLabel(evening.status)
          }}</span>
        </p>
        <h1>{{ evening.title }}</h1>

        <dl class="details">
          <div>
            <dt>Когда</dt>
            <dd>
              {{ formatInterval(evening.starts_at, evening.ends_at) }}
              <span class="hint">(по UTC)</span>
            </dd>
          </div>
          <div>
            <dt>Где</dt>
            <dd>{{ evening.venue_name }}</dd>
          </div>
          <div>
            <dt>Цена</dt>
            <dd>
              <template v-if="samePrice"
                >Вход — {{ formatPrice(evening.price_leader_rub) }}</template
              >
              <template v-else>
                Ведущий — {{ formatPrice(evening.price_leader_rub) }}, ведомая —
                {{ formatPrice(evening.price_follower_rub) }}
              </template>
            </dd>
          </div>
        </dl>

        <section aria-labelledby="attendance-heading" class="box">
          <h2 id="attendance-heading">Кто идёт</h2>
          <p v-if="attendance">
            Идут {{ attendance.counts.total }} из {{ evening.capacity }}
            <template v-if="attendance.counts.leaders > 0 || attendance.counts.followers > 0">
              (ведущих {{ attendance.counts.leaders }}, ведомых {{ attendance.counts.followers }})
            </template>
            . Осталось мест: {{ placesLeft }}.
          </p>
          <ul v-if="attendance?.participants?.length" class="participants">
            <li v-for="(participant, index) in attendance.participants" :key="index">
              {{ participant.nickname }}
              <span v-if="participant.dance_role" class="hint"
                >— {{ roleLabel(participant.dance_role) }}</span
              >
            </li>
          </ul>
        </section>

        <section aria-labelledby="registration-heading" class="box">
          <h2 id="registration-heading">Запись</h2>

          <p v-if="registration" class="notice" role="status">
            {{ registrationNotice }}
            <RouterLink to="/my">Мои записи</RouterLink>
          </p>
          <p v-else-if="isCancelled">Вечер отменён — запись закрыта.</p>
          <p v-else-if="isStarted">Вечер уже начался — запись закрыта.</p>
          <p v-else-if="placesLeft <= 0">Мест на этот вечер больше нет.</p>
          <RegistrationForm
            v-else-if="auth.isLoggedIn"
            :evening="evening"
            @registered="run"
            @sync="run"
          />
          <template v-else>
            <p>Чтобы записаться, войдите.</p>
            <RouterLink
              class="button button--primary"
              :to="{ path: '/login', query: { redirect: route.fullPath } }"
            >
              Войти
            </RouterLink>
          </template>
        </section>
      </article>
    </AsyncBoundary>
  </section>
</template>
