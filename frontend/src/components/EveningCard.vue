<script setup>
// Вечер в афише: категория, название-ссылка, время и место.
import { categoryLabel } from '@/utils/labels.js';
import { formatInterval } from '@/utils/dates.js';

defineProps({
  evening: { type: Object, required: true },
});
</script>

<template>
  <article class="card evening-card">
    <p class="evening-card__meta">
      <span class="tag">{{ categoryLabel(evening.category) }}</span>
    </p>
    <h2 class="evening-card__title">
      <RouterLink class="evening-card__link" :to="`/evenings/${evening.id}`">
        {{ evening.title }}
      </RouterLink>
    </h2>
    <p class="evening-card__when">
      {{ formatInterval(evening.starts_at, evening.ends_at) }}
    </p>
    <p class="evening-card__venue">{{ evening.venue_name }}</p>
  </article>
</template>
