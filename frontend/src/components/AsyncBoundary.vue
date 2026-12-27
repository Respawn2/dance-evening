<script setup>
// Четыре состояния экрана одним компонентом: загрузка, отказ, пусто, данные.
// Экран передаёт состояние через вычисляемые свойства; «пусто» отличается
// от отказа и содержит действие в слоте empty.
defineProps({
  isLoading: { type: Boolean, default: false },
  /** ApiError или ContractError: userMessage, isRetryable, requestId. */
  error: { type: Object, default: null },
  isEmpty: { type: Boolean, default: false },
  emptyMessage: { type: String, default: 'Ничего не найдено' },
});
defineEmits(['retry']);
</script>

<template>
  <div v-if="isLoading" class="state state--loading" role="status" aria-live="polite">
    Загрузка…
  </div>

  <div v-else-if="error" class="state state--error" role="alert">
    <p>{{ error.userMessage }}</p>
    <p v-if="error.requestId" class="state__request">
      Код обращения: <code>{{ error.requestId }}</code>
    </p>
    <button v-if="error.isRetryable" type="button" class="button" @click="$emit('retry')">
      Повторить
    </button>
    <slot name="error"></slot>
  </div>

  <div v-else-if="isEmpty" class="state state--empty">
    <p>{{ emptyMessage }}</p>
    <slot name="empty"></slot>
  </div>

  <slot v-else></slot>
</template>
