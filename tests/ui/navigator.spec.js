// (c) 2014-2026 Andreas Motl <andreas.motl@ip-tools.org>
const { test, expect } = require('./coverage.fixture');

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
  await expect(page.locator('.header-title')).toContainText('PatZilla');

  const layout = await page.evaluate(() => {
    const box = (selector) =>
      document.querySelector(selector).getBoundingClientRect();
    return {
      brand: box('.header-brand'),
      project: box('#project-chooser-area'),
      badge: box('.header-product .environment-badge'),
      title: box('.header-title'),
      divider: box('.header-product .header-divider'),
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
  expect(layout.badge.left).toBeLessThan(layout.title.left);
  expect(layout.title.right).toBeLessThan(layout.divider.left);
  expect(layout.divider.left).toBeLessThan(layout.search.left);
  expect(layout.search.left).toBeLessThan(layout.menu.left);
  expect(layout.menu.left).toBeLessThan(layout.account.left);
  expect(layout.account.right).toBeLessThanOrEqual(layout.right.right);
});

for (const mode of ['liveview', 'print']) {
  test(`hides project, account, and divider controls in ${mode} mode`, async ({ page }) => {
    const response = await page.goto(`/navigator/?mode=${mode}`);

    expect(response?.ok()).toBe(true);
    await page.waitForFunction((expectedMode) => (
      window.navigatorApp?.options.config.get('mode') === expectedMode &&
      window.navigatorApp?.ui
    ), mode);
    for (const selector of ['#project-chooser-area', '.header-account', '.header-divider']) {
      const control = page.locator(selector);
      await expect(control).toBeAttached();
      await expect(control).toHaveCSS('display', 'none');
      await expect(control).toBeHidden();
    }
  });
}

test('hides the header in liveview mode', async ({ page }) => {
  const response = await page.goto('/navigator/?mode=liveview');

  expect(response?.ok()).toBe(true);
  await page.waitForFunction(() => (
    window.navigatorApp?.options.config.get('mode') === 'liveview' &&
    window.navigatorApp?.ui
  ));
  await expect(page.locator('.header-container')).toBeHidden();

  const tops = await page.evaluate(() => {
    const top = (selector) => {
      const element = document.querySelector(selector);
      return element ? element.getBoundingClientRect().top : null;
    };
    return {
      content: top('#content-region'),
      toolbar: top('.search-pager-toolbar'),
      metadata: top('#ops-metadata-region'),
    };
  });
  expect(tops.content).toBe(0);
  expect(tops.toolbar).toBe(0);
  expect(tops.metadata).toBe(0);
});

test('hides product branding on narrow screens', async ({ page }) => {
  await page.setViewportSize({ width: 600, height: 800 });
  const response = await page.goto('/navigator/');

  expect(response?.ok()).toBe(true);
  await expect(page.locator('.header-product')).toBeHidden();
  await expect(page.locator('.header-brand')).toBeVisible();
  await expect(page.locator('#project-chooser-area')).toBeVisible();
  await expect(page.locator('.header-search')).toBeVisible();
  await expect(page.locator('.header-account-button')).toBeVisible();
});

test('keeps the IP product badge italic and centered', async ({ page }) => {
  const response = await page.goto('/navigator/');

  expect(response?.ok()).toBe(true);
  const badge = page.locator('.header-title .circle-icon');
  await expect(badge).toHaveCSS('font-style', 'italic');
  await expect(badge).toHaveText('IP');

  const alignment = await badge.evaluate((element) => {
    const box = element.getBoundingClientRect();
    const range = document.createRange();
    range.selectNodeContents(element);
    const text = range.getBoundingClientRect();
    return {
      dx: (text.left + text.right) / 2 - (box.left + box.right) / 2,
      dy: (text.top + text.bottom) / 2 - (box.top + box.bottom) / 2,
    };
  });
  expect(Math.abs(alignment.dx)).toBeLessThan(2);
  expect(Math.abs(alignment.dy)).toBeLessThan(2);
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
