// Точка входа клиента: хранилище, маршрутизатор и корневой компонент.
import { createPinia } from 'pinia';
import { createApp } from 'vue';

import App from './App.vue';
import { router } from './router/index.js';
import './styles.css';

// Хранилище — раньше маршрутизатора: защита маршрута читает состояние входа
createApp(App).use(createPinia()).use(router).mount('#app');
