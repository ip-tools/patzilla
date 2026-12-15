const { test, expect } = require('./coverage.fixture');

test('renders the pagination widget with an editable page input', async ({ page }) => {
  const errors = [];
  page.on('pageerror', (error) => errors.push(error.message));

  const response = await page.goto('/navigator/');
  expect(response && response.ok()).toBeTruthy();

  await page.waitForFunction(() => Boolean(window.navigatorApp?.paginationViewBottom));

  // Render the pager directly, without running a search against an upstream
  // data source.
  await page.evaluate(() => {
    window.navigatorApp.metadata.set({
      datasource: 'depatisnet',
      result_count: 100,
      page_size: 10,
      maximum_results: 1000,
      pagination_current_page: 1,
    });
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

  // Keep the Start search action aligned with the height of the pager widget.
  const searchBox = await page.locator('.btn-query-perform').boundingBox();
  const pagerBox = await pager.boundingBox();
  expect(Math.abs(searchBox.height - pagerBox.height)).toBeLessThanOrEqual(1);

  // The plugin must attach to the same jQuery instance the application uses.
  expect(await page.evaluate(() => typeof window.jQuery?.fn.jqPagination))
    .toBe('function');

  expect(errors).toEqual([]);
});
