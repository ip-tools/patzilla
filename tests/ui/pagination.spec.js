const { test, expect } = require('@playwright/test');

async function renderPager(page) {
  const errors = [];
  page.on('pageerror', (error) => errors.push(error.message));

  const response = await page.goto('/navigator/');
  expect(response && response.ok()).toBeTruthy();

  await page.waitForFunction(() => Boolean(window.navigatorApp?.paginationViewBottom));

  // Render the pager directly, without running a search against an upstream
  // data source. Record page changes instead of performing them.
  await page.evaluate(() => {
    window.__paginationSearches = [];
    window.navigatorApp.perform_search = (options) => {
      window.__paginationSearches.push({type: 'search', options});
    };
    window.navigatorApp.perform_numberlistsearch = (options) => {
      window.__paginationSearches.push({type: 'numberlist', options});
    };

    window.navigatorApp.metadata.set({
      datasource: 'depatisnet',
      result_count: 100,
      page_size: 10,
      maximum_results: 1000,
      pagination_current_page: 1,
      reviewmode: false,
    });

    const pager = window.navigatorApp.paginationViewBottom;
    pager.render();

    // Ignore late search results from the asynchronous application boot so
    // they cannot re-render the pager during the test.
    pager.stopListening();
  });

  return errors;
}

test('renders a compact pager with an editable page input', async ({page}) => {
  const errors = await renderPager(page);

  const pager = page.locator('#ops-pagination-region-bottom .pagination');
  const input = pager.locator('input');

  await expect(input).toBeVisible();
  await expect(input).toHaveValue('Page 1 of 10');
  await expect(input).not.toHaveAttribute('readonly');

  await expect(pager.locator('.first')).toHaveClass(/disabled/);
  await expect(pager.locator('.previous')).toHaveClass(/disabled/);
  await expect(pager.locator('.next')).not.toHaveClass(/disabled/);
  await expect(pager.locator('.last')).not.toHaveClass(/disabled/);

  expect(errors).toEqual([]);
});

test('pages through results from the controls and the page input', async ({page}) => {
  const errors = await renderPager(page);

  const pager = page.locator('#ops-pagination-region-bottom .pagination');
  const input = pager.locator('input');

  await pager.locator('.next').click();
  await expect(input).toHaveValue('Page 2 of 10');
  await expect(pager.locator('.first')).not.toHaveClass(/disabled/);

  await pager.locator('.previous').click();
  await expect(input).toHaveValue('Page 1 of 10');

  await pager.locator('.last').click();
  await expect(input).toHaveValue('Page 10 of 10');
  await expect(pager.locator('.next')).toHaveClass(/disabled/);
  await expect(pager.locator('.last')).toHaveClass(/disabled/);

  await input.click();
  await input.fill('5');
  await input.press('Enter');
  await expect(input).toHaveValue('Page 5 of 10');

  expect(await page.evaluate(() => window.__paginationSearches
    .filter((search) => search.options?.page)
    .map((search) => search.options.page))).toEqual([2, 1, 10, 5]);
  expect(errors).toEqual([]);
});

test('keeps the current page when the input is invalid', async ({page}) => {
  const errors = await renderPager(page);

  const pager = page.locator('#ops-pagination-region-bottom .pagination');
  const input = pager.locator('input');

  await pager.locator('.next').click();
  await input.click();
  await input.fill('99');
  await input.press('Enter');

  await expect(input).toHaveValue('Page 2 of 10');
  expect(await page.evaluate(() => window.__paginationSearches
    .filter((search) => search.options?.page)
    .map((search) => search.options.page))).toEqual([2]);
  expect(errors).toEqual([]);
});
