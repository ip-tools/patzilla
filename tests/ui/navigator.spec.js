const { test, expect } = require('@playwright/test');

test('navigator loads the query builder', async ({ page }) => {
  const response = await page.goto('/navigator/');

  expect(response?.ok()).toBe(true);
  await expect(page.locator('#querybuilder-area')).toBeAttached();
});

test('patent view boots the embedded navigator', async ({ page }) => {
  const errors = [];
  page.on('pageerror', (error) => errors.push(error.message));

  const response = await page.goto('/navigator/view/pn/EP0666667A2');

  expect(response?.ok()).toBe(true);
  await page.waitForFunction(() => Boolean(window.navigatorApp?.embeddingController));
  expect(errors).toEqual([]);
});
