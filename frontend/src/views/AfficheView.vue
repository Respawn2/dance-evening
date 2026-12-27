<script setup>
// Афиша: анонсированные вечера и фильтр по категории.
//
// Фильтр живёт в адресе страницы: выбранный раздел можно обновить, открыть
// ссылкой и вернуться к нему кнопкой «назад».
import { computed, watch } from 'vue';
import { useRoute, useRouter } from 'vue-router';

import { fetchEvenings } from '@/api/evenings.js';
import AsyncBoundary from '@/components/AsyncBoundary.vue';
import EveningCard from '@/components/EveningCard.vue';
import { useAsyncState } from '@/composables/useAsyncState.js';
import { CATEGORY_LABELS } from '@/utils/labels.js';

const route = useRoute();
const router = useRouter();

const categories = Object.entries(CATEGORY_LABELS);
const category = computed(() =>
  typeof route.query.category === 'string' ? route.query.category : '',
);

const { data, error, isLoading, run } = useAsyncState(() => fetchEvenings(category.value || null));
const isEmpty = computed(() => data.value?.items.length === 0);
const emptyMessage = computed(() =>
  category.value ? 'По этой категории вечеров пока нет' : 'Вечеров пока нет',
);

watch(category, () => run(), { immediate: true });

function selectCategory(value) {
  router.push(value ? { query: { category: value } } : {});
}
</script>

<template>
  <section class="page">
    <h1>Афиша</h1>

    <fieldset class="filter">
      <legend>Категория</legend>
      <div class="filter__options">
        <div class="choice">
          <input
            id="category-all"
            :checked="category === ''"
            name="category"
            type="radio"
            @change="selectCategory('')"
          />
          <label for="category-all">Все</label>
        </div>
        <div v-for="[value, label] in categories" :key="value" class="choice">
          <input
            :id="`category-${value}`"
            :checked="category === value"
            name="category"
            type="radio"
            @change="selectCategory(value)"
          />
          <label :for="`category-${value}`">{{ label }}</label>
        </div>
      </div>
    </fieldset>

    <p class="hint">Время в афише — по UTC</p>

    <AsyncBoundary
      :empty-message="emptyMessage"
      :error="error"
      :is-empty="isEmpty"
      :is-loading="isLoading"
      @retry="run"
    >
      <template #empty>
        <RouterLink v-if="category" class="button" to="/">Показать все</RouterLink>
      </template>
      <ul class="cards">
        <li v-for="evening in data?.items ?? []" :key="evening.id">
          <EveningCard :evening="evening" />
        </li>
      </ul>
    </AsyncBoundary>
  </section>
</template>
