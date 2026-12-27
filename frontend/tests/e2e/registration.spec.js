// Сквозные сценарии: поиск по роли и подписи, как находит пользователь.
import { expect, test } from '@playwright/test';

const DANCE_ID = 'eeeeeeee-0000-4000-8000-000000000001';
const DANCE_TITLE = 'Бачата в баре «Ленинград»';
const PASSWORD = process.env.TEST_PASSWORD ?? 'dance-evening-2026';
const notice = (page) => page.getByRole('status').filter({ hasText: 'Вы записаны' });

test.describe('вход, запись и отмена', () => {
  // Сценарий начинает без входа, хотя остальные работают с сохранённым состоянием
  test.use({ storageState: { cookies: [], origins: [] } });

  test('посетитель записывается на танцевальный вечер и отменяет запись', async ({ page }) => {
    await page.goto('/my');
    await expect(page).toHaveURL(/\/login\?redirect=\/my$/);

    await page.getByLabel('Электронная почта').fill('alice@example.com');
    await page.getByLabel('Пароль').fill(PASSWORD);
    await page.getByRole('button', { name: 'Войти' }).click();

    await expect(page.getByRole('heading', { level: 1, name: 'Мои записи' })).toBeVisible();
    // Действующих записей нет: подготовка прогона их сняла, отменённые остались в истории
    await expect(page.getByRole('status')).toHaveCount(0);
    await expect(page.getByText('Действует')).toHaveCount(0);

    await page.getByRole('navigation').getByRole('link', { name: 'Афиша' }).click();
    await expect(page.getByRole('heading', { level: 1, name: 'Афиша' })).toBeVisible();
    await page.getByRole('link', { name: DANCE_TITLE }).click();

    await expect(page.getByRole('heading', { level: 1, name: DANCE_TITLE })).toBeVisible();
    const register = page.getByRole('button', { name: 'Записаться' });
    await expect(register).toBeDisabled();
    await page.getByLabel('Ведомая').check();
    await expect(register).toBeEnabled();
    await register.click();

    await expect(notice(page)).toHaveText(/Вы записаны на этот вечер, роль — Ведомая\./);

    await page.getByRole('navigation').getByRole('link', { name: 'Мои записи' }).click();
    // Отменённые записи прошлых прогонов остаются в истории: ищем действующую
    const live = page.getByRole('listitem').filter({ hasText: 'Действует' });
    await expect(live.getByRole('heading', { level: 2, name: DANCE_TITLE })).toBeVisible();
    await live.getByRole('button', { name: 'Отменить' }).click();

    await expect(page.getByRole('status').filter({ hasText: 'Запись отменена' })).toBeVisible();
    await expect(page.getByRole('button', { name: 'Отменить' })).toHaveCount(0);
    await expect(page.getByText('Отменена').first()).toBeVisible();
  });

  test('неизвестный вечер — понятный отказ с выходом к афише', async ({ page }) => {
    await page.goto('/evenings/00000000-0000-4000-8000-000000000000');

    const alert = page.getByRole('alert');
    await expect(alert).toContainText('Вечер не найден');
    await expect(alert).toContainText('Код обращения');
    await page.getByRole('link', { name: 'К афише' }).click();
    await expect(page.getByRole('heading', { level: 1, name: 'Афиша' })).toBeVisible();
  });
});

test('двойной щелчок по «Записаться» создаёт одну запись', async ({ page }) => {
  const attendancePath = `/api/v1/evenings/${DANCE_ID}/attendance`;
  const attendance = async () => (await page.request.get(attendancePath)).json();
  const before = await attendance();

  await page.goto(`/evenings/${DANCE_ID}`);
  await page.getByLabel('Ведущий').check();
  await page.getByRole('button', { name: 'Записаться' }).click({ clickCount: 2 });

  await expect(notice(page)).toBeVisible();
  // Состав кешируется на 5 секунд (ADR-0005): ждём, пока кеш устареет
  await expect
    .poll(async () => (await attendance()).counts, { timeout: 10_000 })
    .toEqual({
      ...before.counts,
      total: before.counts.total + 1,
      leaders: before.counts.leaders + 1,
    });

  // Состояние возвращается к исходному для следующего прогона
  await page.getByRole('navigation').getByRole('link', { name: 'Мои записи' }).click();
  await page.getByRole('button', { name: 'Отменить' }).click();
  await expect(page.getByRole('button', { name: 'Отменить' })).toHaveCount(0);
});
