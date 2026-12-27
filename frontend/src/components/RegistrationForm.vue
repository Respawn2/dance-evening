<script setup>
// Форма записи: роль выбирается из allowed_dance_roles вечера, на отправку
// формы выдаётся один ключ идемпотентности, ошибки полей — у самого поля.
//
// Двойной щелчок по кнопке не создаёт две записи: кнопка блокируется на время
// отправки, а повторный запрос с тем же ключом возвращает первую запись.
import { computed, ref } from 'vue';

import { createRegistration } from '@/api/registrations.js';
import { formatPrice, hasStarted } from '@/utils/dates.js';
import { roleLabel } from '@/utils/labels.js';

const props = defineProps({
  /** Страница вечера: id, starts_at, status, allowed_dance_roles, цены. */
  evening: { type: Object, required: true },
});
const emit = defineEmits(['registered', 'sync']);

const roles = computed(() => props.evening.allowed_dance_roles ?? []);
const needsRole = computed(() => roles.value.length > 0);
const priceFor = (role) =>
  role === 'leader' ? props.evening.price_leader_rub : props.evening.price_follower_rub;

const role = ref(null);
const submitting = ref(false);
/** ApiError последней отправки. */
const error = ref(null);

const isClosed = computed(
  () => props.evening.status === 'cancelled' || hasStarted(props.evening.starts_at),
);
const isDisabled = computed(
  () => submitting.value || isClosed.value || (needsRole.value && role.value === null),
);
const roleErrors = computed(() =>
  (error.value?.fields ?? []).filter((item) => item.field === 'dance_role'),
);

// Ключ живёт, пока не изменится роль: повтор той же отправки уходит с тем же
// ключом и возвращает первую запись, изменённая форма — новый ключ
let keyedRole;
let idempotencyKey = null;

function keyFor(selected) {
  if (keyedRole !== selected) {
    keyedRole = selected;
    idempotencyKey = newKey();
  }
  return idempotencyKey;
}

function newKey() {
  if (typeof crypto.randomUUID === 'function') {
    return crypto.randomUUID();
  }
  // Без защищённого контекста (HTTP) randomUUID нет: ключ из случайных байт
  const bytes = crypto.getRandomValues(new Uint8Array(16));
  return Array.from(bytes, (byte) => byte.toString(16).padStart(2, '0')).join('');
}

async function submit() {
  // Блокировка кнопки не останавливает отправку формы клавишей Enter
  if (submitting.value) {
    return;
  }
  error.value = null;
  submitting.value = true;
  try {
    const registration = await createRegistration(props.evening.id, role.value, keyFor(role.value));
    emit('registered', registration);
  } catch (caught) {
    if (caught.status === 409 && caught.type.endsWith('/already-registered')) {
      // Запись уже есть — например, сделана в другой вкладке; экран сверяется
      emit('sync');
    } else {
      error.value = caught;
    }
  } finally {
    submitting.value = false;
  }
}
</script>

<template>
  <form class="form registration-form" novalidate @submit.prevent="submit">
    <fieldset v-if="needsRole" class="form__group">
      <legend class="form__legend">Роль в паре</legend>
      <div v-for="option in roles" :key="option" class="choice">
        <input
          :id="`role-${option}`"
          v-model="role"
          :aria-invalid="roleErrors.length > 0"
          :aria-describedby="roleErrors.length > 0 ? 'role-error' : undefined"
          :value="option"
          name="dance_role"
          type="radio"
        />
        <label :for="`role-${option}`">
          {{ roleLabel(option) }} — {{ formatPrice(priceFor(option)) }}
        </label>
      </div>
      <p v-for="item in roleErrors" id="role-error" :key="item.message" class="form__error">
        {{ item.message }}
      </p>
    </fieldset>

    <p v-if="error && roleErrors.length === 0" class="alert" role="alert">
      {{ error.userMessage }}
    </p>

    <button class="button button--primary" :disabled="isDisabled" type="submit">
      {{ submitting ? 'Записываем…' : 'Записаться' }}
    </button>
  </form>
</template>
