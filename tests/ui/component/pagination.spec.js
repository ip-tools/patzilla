// (c) 2014-2026 Andreas Motl <andreas.motl@ip-tools.org>
const { test, expect } = require('../coverage.fixture');

test('renders the pagination widget with an editable page input', async ({ page }) => {
  const errors = [];
  page.on('pageerror', (error) => errors.push(error.message));

  const response = await page.goto('/navigator/');
  expect(response && response.ok()).toBeTruthy();

  await page.waitForFunction(() => Boolean(window.navigatorApp?.paginationViewBottom));

  // Render the pagers directly, without running a search against an upstream
  // data source.
  await page.evaluate(() => {
    window.navigatorApp.metadata.set({
      datasource: 'depatisnet',
      result_count: 100,
      page_size: 10,
      maximum_results: 1000,
      pagination_current_page: 1,
    });
    window.navigatorApp.paginationViewTop.render();
    window.navigatorApp.paginationViewBottom.render();
  });

  const pager = page.locator('#ops-pagination-region-bottom .pagination');
  const input = pager.locator('input');

  await expect(input).toBeVisible();
  await expect(input).toHaveValue('Page 1 of 10');
  await expect(input).not.toHaveAttribute('readonly');
  expect(await input.evaluate((element) => element.readOnly)).toBe(false);
  await input.fill('2');
  await expect(input).toHaveValue('2');

  // Keep the Start search action aligned with the pager widget next to it.
  const searchBox = await page.locator('.btn-query-perform').boundingBox();
  const topPagerBox = await page.locator('#ops-pagination-region-top .pagination').boundingBox();
  expect(Math.abs(searchBox.height - topPagerBox.height)).toBeLessThanOrEqual(1);
  expect(Math.abs(searchBox.y - topPagerBox.y)).toBeLessThanOrEqual(1);

  // The plugin must attach to the same jQuery instance the application uses.
  expect(await page.evaluate(() => typeof window.jQuery?.fn.jqPagination))
    .toBe('function');

  expect(errors).toEqual([]);
});
