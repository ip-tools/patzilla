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

test('organizes header navigation from left to right', async ({ page }) => {
  const response = await page.goto('/navigator/');

  expect(response?.ok()).toBe(true);
  await expect(page.locator('#project-chooser-name')).toBeVisible();
  await expect(page.locator('.header-brand-icon'))
    .toHaveAttribute('src', '/static/img/icons/patzilla.svg');

  const layout = await page.evaluate(() => {
    const box = (selector) =>
      document.querySelector(selector).getBoundingClientRect();
    return {
      brand: box('.header-brand'),
      project: box('#project-chooser-area'),
      search: box('.header-search'),
      account: box('.header-account-button'),
      menu: box('#menu-region .menu-opener'),
      left: box('.header-content-left'),
      right: box('.header-content-right'),
    };
  });

  expect(layout.brand.left).toBeLessThan(layout.project.left);
  expect(layout.project.right).toBeLessThanOrEqual(layout.left.right);
  expect(layout.left.right).toBeLessThan(layout.right.left);
  expect(layout.search.left).toBeLessThan(layout.account.left);
  expect(layout.account.left).toBeLessThan(layout.menu.left);
  expect(layout.menu.right).toBeLessThanOrEqual(layout.right.right);
});

test.describe('result count formatting', () => {
  test.use({ locale: 'en-US' });

  test('formats the total result count', async ({ page }) => {
    const errors = [];
    page.on('pageerror', (error) => errors.push(error.message));

    const response = await page.goto('/navigator/');
    expect(response?.ok()).toBe(true);
    // Project and basket bootstrapping is asynchronous and resets the metadata
    // after the view has rendered.
    await page.waitForFunction(() => Boolean(window.navigatorApp?.basketModel));

    await page.evaluate(() => {
      window.navigatorApp.metadata.set('result_count', 16384);
    });

    await expect(page.locator('#result-count-total')).toHaveText('16,384');
    expect(errors).toEqual([]);
  });
});

test('keeps header branding within the viewport', async ({ page }) => {
  const response = await page.goto('/navigator/');

  expect(response?.ok()).toBe(true);
  const layout = await page.evaluate(() => ({
    viewport: window.innerWidth,
    scrollWidth: document.body.scrollWidth,
    logoRight: document.querySelector('.header-content-right')
      .getBoundingClientRect().right,
  }));
  expect(layout.scrollWidth).toBeLessThanOrEqual(layout.viewport);
  expect(layout.logoRight).toBeLessThanOrEqual(layout.viewport);
});

test('patent view boots the embedded navigator', async ({ page }) => {
  const errors = [];
  page.on('pageerror', (error) => errors.push(error.message));

  const response = await page.goto('/navigator/view/pn/EP0666667A2');

  expect(response?.ok()).toBe(true);
  await page.waitForFunction(() => Boolean(window.navigatorApp?.embeddingController));
  expect(errors).toEqual([]);
});
