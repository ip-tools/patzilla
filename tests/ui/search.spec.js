// (c) 2014-2026 Andreas Motl <andreas.motl@ip-tools.org>
const { test, expect } = require('./coverage.fixture');

test.use({ storageState: { cookies: [], origins: [] } });

async function openNavigator(page) {
  const response = await page.goto('/navigator/');
  expect(response?.ok()).toBe(true);
  await page.waitForFunction(() => Boolean(window.navigatorApp?.ui));
  await expect(page.locator('#querybuilder-area')).toBeVisible();
}

test('shows search activity in the header and search action', async ({ page }) => {
  await openNavigator(page);

  const search = page.locator('.header-search');
  const icon = search.locator('.material-icons');
  const spinner = search.locator('.header-search-spinner');
  const activityIndicator = page.locator('.search-activity-indicator');
  const activityIdler = activityIndicator.locator('.idler');
  const activitySpinner = activityIndicator.locator('.spinner');
  const startButton = page.locator('.btn-query-perform');

  await expect(icon).toBeVisible();
  await expect(icon).toHaveText('search');
  await expect(spinner).toBeHidden();
  await expect(activityIndicator).toBeVisible();
  await expect(activityIdler).toBeVisible();
  await expect(activitySpinner).toBeHidden();

  // The activity indicator sits left of the Start search action.
  const indicatorBox = await activityIndicator.boundingBox();
  const startBox = await startButton.boundingBox();
  expect(indicatorBox.x).toBeLessThan(startBox.x);

  const center = (locator) => locator.evaluate((element) => {
    const box = element.getBoundingClientRect();
    return { x: box.x + box.width / 2, y: box.y + box.height / 2 };
  });
  const iconCenter = await center(icon);

  await page.evaluate(() => window.navigatorApp.ui.indicate_activity(true));
  await expect(icon).toBeHidden();
  await expect(spinner).toBeVisible();
  await expect(activityIdler).toBeHidden();
  await expect(activitySpinner).toBeVisible();

  // The spinner replaces the icon and rotates in place, without orbiting.
  const firstCenter = await center(spinner);
  expect(Math.abs(firstCenter.x - iconCenter.x)).toBeLessThan(1);
  expect(Math.abs(firstCenter.y - iconCenter.y)).toBeLessThan(1);
  await page.waitForTimeout(250);
  const secondCenter = await center(spinner);
  expect(Math.abs(firstCenter.x - secondCenter.x)).toBeLessThan(1);
  expect(Math.abs(firstCenter.y - secondCenter.y)).toBeLessThan(1);

  await page.evaluate(() => window.navigatorApp.ui.indicate_activity(false));
  await expect(icon).toBeVisible();
  await expect(spinner).toBeHidden();
  await expect(activityIdler).toBeVisible();
  await expect(activitySpinner).toBeHidden();
});

test('places the Start search help below the button', async ({ page }) => {
  await openNavigator(page);

  await page.locator('.btn-query-perform').hover();

  const popover = page.locator('.popover.show');
  await expect(popover).toBeVisible();
  await expect(popover).toHaveAttribute('data-popper-placement', 'bottom');
});

test('shows search activity next to the search action on the search and review tabs', async ({ page }) => {
  const pending = [];
  await page.route('**/api/ops/published-data/search**', (route) => {
    pending.push(route);
  });

  await openNavigator(page);
  await page.waitForFunction(() => Boolean(window.navigatorApp?.basketModel));

  const searchIndicator = page.locator('.search-activity-indicator');
  const searchIdler = searchIndicator.locator('.idler');
  const searchSpinner = searchIndicator.locator('.spinner');
  const reviewPlaceholder = page.locator('.search-activity-placeholder');
  const reviewIdler = reviewPlaceholder.locator('.idler');
  const reviewSpinner = reviewPlaceholder.locator('.spinner');
  const waitForRequest = () => page.waitForRequest('**/api/ops/published-data/search**');
  const fulfillSearch = async () => {
    await expect.poll(() => pending.length).toBeGreaterThan(0);
    await pending.shift().fulfill({ status: 404, body: '' });
  };

  // The Search tab displays the spinner left of the Start search action.
  await page.locator('#querybuilder-flavor-chooser [data-value="cql"]').click();
  await expect(page.locator('#query')).toBeVisible();
  await page.locator('#query').fill('title=test');
  const searchHeight = (await page.locator('.btn-query-perform').boundingBox()).height;
  await expect(searchIdler).toBeVisible();
  await expect(searchSpinner).toBeHidden();
  let request = waitForRequest();
  await page.locator('.btn-query-perform').click();
  await request;
  await expect(searchIdler).toBeHidden();
  await expect(searchSpinner).toBeVisible();
  await fulfillSearch();
  await expect(searchIdler).toBeVisible();
  await expect(searchSpinner).toBeHidden();

  // Review replaces the search action with an inactive placeholder that hosts the spinner.
  await page.evaluate(async () => {
    await window.navigatorApp.basketModel.add('EP1000000A1');
  });
  await expect(searchIndicator).toBeVisible();
  request = waitForRequest();
  await page.locator('#project-workspace-tab-review').click();
  await request;
  await expect(searchIndicator).toBeHidden();
  await expect(reviewPlaceholder).toBeVisible();
  const placeholderHeight = (await reviewPlaceholder.boundingBox()).height;
  expect(Math.abs(placeholderHeight - searchHeight)).toBeLessThanOrEqual(1);
  await expect(reviewIdler).toBeHidden();
  await expect(reviewSpinner).toBeVisible();
  await fulfillSearch();
  await expect(reviewIdler).toBeVisible();
  await expect(reviewSpinner).toBeHidden();
});
