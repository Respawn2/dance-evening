// Сценарий только с клавиатуры: вход, запись и отмена без мыши.
// Фокус ведётся клавишей Tab, выбор — пробелом или Enter, как делает посетитель,
// который не пользуется мышью.
import { expect, test } from '@playwright/test';

const DANCE_PATH = '/evenings/eeeeeeee-0000-4000-8000-000000000001'; // танцевальный: есть роли в паре
const PASSWORD = process.env.TEST_PASSWORD ?? 'dance-evening-2026';

/** Где находится фокус: имя тега, идентификатор и видимый текст. */
function focused(page) {
  return page.evaluate(() => {
    const element = document.activeElement;
    return {
      tag: element?.tagName ?? '',
      id: element?.id ?? '',
      text: (element?.textContent ?? '').trim(),
    };
  });
}

/** Жмёт Tab, пока фокус не окажется на нужном элементе (не дольше limit шагов). */
async function tabTo(page, reached, limit = 25) {
  for (let step = 0; step <= limit; step += 1) {
    const current = await focused(page);
    if (reached(current)) {
      return current;
    }
    await page.keyboard.press('Tab');
  }
  throw new Error(`Фокус не дошёл до элемента за ${limit} шагов Tab`);
}

test.describe('клавиатура', () => {
  test.use({ storageState: { cookies: [], origins: [] } });

  test('вход, запись и отмена проходятся без мыши', async ({ page }) => {
    await page.goto(DANCE_PATH);
    await expect(page.getByRole('heading', { level: 2, name: 'Запись' })).toBeVisible();

    // Ссылка «Войти» в разделе записи: Enter по ссылке открывает вход
    await tabTo(page, (focus) => focus.tag === 'A' && focus.text === 'Войти');
    await page.keyboard.press('Enter');
    await expect(page).toHaveURL(/\/login/);

    await tabTo(page, (focus) => focus.id === 'email');
    await page.keyboard.type('alice@example.com');
    await page.keyboard.press('Tab');
    expect((await focused(page)).id).toBe('password');
    await page.keyboard.type(PASSWORD);
    await page.keyboard.press('Tab');
    const button = await focused(page);
    expect(button.tag).toBe('BUTTON');
    expect(button.text).toBe('Войти');
    await page.keyboard.press('Enter');
    await expect(page.getByRole('button', { name: 'Выйти' })).toBeVisible();

    // Вечер открыт: Tab останавливается на группе ролей, стрелка выбирает
    // «Ведомую» (одна остановка Tab на группу — стандартное поведение
    // переключателей), запись — Enter на кнопке
    await page.goto(DANCE_PATH);
    await expect(page.getByLabel('Ведомая')).toBeVisible();
    await tabTo(page, (focus) => focus.id === 'role-leader');
    await page.keyboard.press('ArrowRight');
    await expect(page.getByLabel('Ведомая')).toBeChecked();
    await tabTo(page, (focus) => focus.tag === 'BUTTON' && focus.text === 'Записаться');
    await page.keyboard.press('Enter');
    await expect(page.getByRole('status').filter({ hasText: 'Вы записаны' })).toBeVisible();

    // «Мои записи» через навигацию, отмена — Enter на кнопке
    await tabTo(page, (focus) => focus.tag === 'A' && focus.text === 'Мои записи');
    await page.keyboard.press('Enter');
    await expect(page.getByRole('heading', { level: 1, name: 'Мои записи' })).toBeVisible();
    await expect(page.getByRole('button', { name: 'Отменить' })).toBeVisible();
    await tabTo(page, (focus) => focus.tag === 'BUTTON' && focus.text === 'Отменить');
    await page.keyboard.press('Enter');
    await expect(page.getByRole('status').filter({ hasText: 'Запись отменена' })).toBeVisible();
    await expect(page.getByRole('button', { name: 'Отменить' })).toHaveCount(0);
  });
});
