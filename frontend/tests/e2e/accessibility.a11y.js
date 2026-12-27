// Доступность четырёх экранов по WCAG 2.0/2.1 уровня A и AA (axe-core).
// «Мои записи» открываются с сохранённым состоянием входа из global-setup.
import AxeBuilder from '@axe-core/playwright';
import { expect, test } from '@playwright/test';

const SCREENS = [
  ['афиша', '/'],
  ['страница вечера', '/evenings/eeeeeeee-0000-4000-8000-000000000001'],
  ['вход', '/login'],
  ['мои записи', '/my'],
];

for (const [name, path] of SCREENS) {
  test(`доступен: ${name}`, async ({ page }) => {
    await page.goto(path);
    await page.getByRole('heading', { level: 1 }).waitFor();

    const results = await new AxeBuilder({ page })
      .withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa'])
      .analyze();

    expect(results.violations, JSON.stringify(results.violations, null, 2)).toEqual([]);
  });
}
