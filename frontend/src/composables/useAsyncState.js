// Состояние асинхронного экрана: загрузка, отказ, данные.
//
// Четыре состояния экрана различаются здесь и в AsyncBoundary: «пусто» —
// это данные без записей, «отказ» — их не удалось получить. Без различения
// пользователь не может понять, вечеров нет или сервис сломан.

import { ref, shallowRef } from 'vue';

/**
 * @template T
 * @param {(…args: any[]) => Promise<T>} loader загрузка данных экрана
 */
export function useAsyncState(loader) {
  /** @type {import('vue').ShallowRef<T|null>} */
  const data = shallowRef(null);
  /** @type {import('vue').Ref<Error|null>} отказ последней загрузки */
  const error = ref(null);
  const isLoading = ref(false);

  async function run(...args) {
    isLoading.value = true;
    error.value = null;
    try {
      data.value = await loader(...args);
    } catch (caught) {
      error.value = caught;
      data.value = null;
    } finally {
      isLoading.value = false;
    }
  }

  return { data, error, isLoading, run };
}
