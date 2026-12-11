const { test, expect } = require('@playwright/test');

test('navigator loads the query builder', async ({ page }) => {
  const response = await page.goto('/navigator/');

  expect(response?.ok()).toBe(true);
  await expect(page.locator('#querybuilder-area')).toBeAttached();
});

test('uses the previous info palette and environment badge', async ({ page }) => {
  const response = await page.goto('/navigator/');

  expect(response?.ok()).toBe(true);
  const badge = page.locator('.environment-badge .badge');
  await expect(badge).toHaveClass(/text-bg-info/);
  await expect(badge).toHaveCSS('background-color', 'rgb(23, 162, 184)');
  await expect(page.locator('.btn-info').first())
    .toHaveCSS('background-color', 'rgb(23, 162, 184)');
});

test('patent view boots the embedded navigator', async ({ page }) => {
  const errors = [];
  page.on('pageerror', (error) => errors.push(error.message));

  const response = await page.goto('/navigator/view/pn/EP0666667A2');

  expect(response?.ok()).toBe(true);
  await page.waitForFunction(() => Boolean(window.navigatorApp?.embeddingController));
  expect(errors).toEqual([]);
});
