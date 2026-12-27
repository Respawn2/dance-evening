<script setup>
// Корневой компонент: шапка и текущий экран.
import AppHeader from '@/components/AppHeader.vue';
</script>

<template>
  <a class="skip-link" href="#main">К содержанию</a>
  <AppHeader />
  <main id="main" class="layout">
    <RouterView />
  </main>
</template>
