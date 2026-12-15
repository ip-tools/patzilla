const { test, expect } = require('@playwright/test');

test.use({ storageState: { cookies: [], origins: [] } });

async function openNavigator(page) {
  const response = await page.goto('/navigator/');
  expect(response?.ok()).toBe(true);
  await expect(page.locator('#querybuilder-area')).toBeVisible();
}

test('navigates the workspace panes', async ({ page }) => {
  await openNavigator(page);

  const tabs = page.locator('[data-workspace-tab]');
  const labels = ['Search', 'Edit', 'Review', 'Export', 'Keywords', 'Settings'];
  const icons = ['search', 'edit', 'rate_review', 'file_download', 'local_offer', 'settings'];
  for (const [index, label] of labels.entries()) {
    await expect(tabs.nth(index)).toContainText(label);
    await expect(tabs.nth(index).locator('.material-icons')).toHaveText(icons[index]);
  }
  await expect(page.locator('#project-workspace-tab-search')).toHaveAttribute('aria-selected', 'true');
  await expect(page.locator('#project-workspace-pane-search')).toBeVisible();
  await expect(page.locator('.workspace-header #basket-region .basket-status')).toBeVisible();

  await page.locator('#project-workspace-tab-edit').click();
  await expect(page.locator('#project-workspace-tab-edit')).toHaveClass(/active/);
  await expect(page.locator('#project-workspace-tab-edit')).toHaveAttribute('aria-selected', 'true');
  await expect(page.locator('#project-workspace-pane-edit')).toBeVisible();
  await expect(page.locator('#project-workspace-pane-search')).toBeHidden();
  await expect(page.locator('.workspace-header #basket-region .basket-status')).toBeVisible();

  await page.locator('#project-workspace-tab-settings').click();
  await expect(page.locator('#project-workspace-pane-settings')).toBeVisible();
  await expect(page.locator('#project-workspace-pane-edit')).toBeHidden();
  await expect(page.locator('#project-workspace-tab-settings')).toHaveAttribute('tabindex', '0');
  await expect(page.locator('#project-workspace-tab-search')).toHaveAttribute('tabindex', '-1');
  await expect(page.locator('.workspace-header #basket-region .basket-status')).toBeVisible();

  // Restore the search view through the tab keyboard navigation.
  await page.locator('#project-workspace-tab-settings').press('Home');
  await expect(page.locator('#project-workspace-tab-search')).toHaveClass(/active/);
  await expect(page.locator('#project-workspace-pane-search')).toBeVisible();

  // Arrow navigation must also update the active indicator.
  await page.locator('#project-workspace-tab-search').focus();
  await page.keyboard.press('ArrowRight');
  const edit = page.locator('#project-workspace-tab-edit');
  await expect(edit).toHaveClass(/active/);
  await expect(edit).toHaveCSS('border-bottom-color', 'rgb(36, 41, 47)');
  await expect(edit).toHaveCSS('outline-offset', '2px');
  await expect(page.locator('#project-workspace-pane-edit')).toBeVisible();
});

test('skips hidden tabs in keyboard navigation', async ({ page }) => {
  await openNavigator(page);
  await page.evaluate(() => {
    document.querySelector('[data-workspace-tab="export"]').style.display = 'none';
    document.querySelector('[data-workspace-tab="keywords"]').style.display = 'none';
  });

  const review = page.locator('#project-workspace-tab-review');
  await review.focus();
  await review.press('ArrowRight');

  await expect(page.locator('#project-workspace-tab-settings')).toHaveClass(/active/);
  await expect(page.locator('#project-workspace-pane-settings')).toBeVisible();
});

test('keeps active tab and keyboard focus aligned when tabs are unavailable', async ({ page }) => {
  await openNavigator(page);
  await page.evaluate(() => {
    window.navigatorApp.keywords.module_available = false;
  });

  const review = page.locator('#project-workspace-tab-review');
  await review.focus();
  await review.press('ArrowRight');

  // Empty Export and unavailable Keywords are skipped.
  const settings = page.locator('#project-workspace-tab-settings');
  await expect(settings).toHaveClass(/active/);
  await expect(settings).toBeFocused();
});

test('returns to the search pane from the header search action', async ({ page }) => {
  await openNavigator(page);

  await page.locator('#project-workspace-tab-edit').click();
  await expect(page.locator('#project-workspace-pane-edit')).toBeVisible();

  await page.locator('.header-search').click();
  await expect(page.locator('#project-workspace-tab-search')).toHaveClass(/active/);
  await expect(page.locator('#project-workspace-tab-search')).toHaveAttribute('aria-selected', 'true');
  await expect(page.locator('#project-workspace-pane-search')).toBeVisible();
  await expect(page.locator('#project-workspace-pane-edit')).toBeHidden();
});

test('runs the review action from the review tab', async ({ page }) => {
  await page.route('**/api/ops/published-data/search**', (route) => {
    route.fulfill({ status: 404, body: '' });
  });
  await openNavigator(page);

  await page.waitForFunction(() => Boolean(window.navigatorApp?.basketModel));
  await page.evaluate(async () => {
    await window.navigatorApp.basketModel.add('EP1000000A1');
  });

  await page.locator('#project-workspace-tab-edit').click();
  await page.locator('#project-workspace-tab-edit').focus();
  await page.keyboard.press('ArrowRight');

  // Review runs the search action and keeps its tab selected.
  await expect(page.locator('#project-workspace-tab-review')).toHaveClass(/active/);
  await expect(page.locator('#project-workspace-tab-review')).toHaveAttribute('aria-selected', 'true');
  await expect(page.locator('#project-workspace-tab-search')).toHaveAttribute('aria-selected', 'false');
  await expect(page.locator('#project-workspace-pane-search')).toBeVisible();
  await expect.poll(() => page.evaluate(() => (
    window.navigatorApp.metadata.get('reviewmode')
  ))).toBe(true);

  // Review hides search controls but keeps the activity placeholder and pager toolbar.
  await expect(page.locator('#querybuilder-basket-area')).toBeHidden();
  await expect(page.locator('.start-search-buttons')).toBeHidden();
  await expect(page.locator('.search-activity-placeholder')).toBeVisible();
  await expect(page.locator('.search-pager-toolbar')).toBeAttached();
  await expect(page.locator('#ops-pagination-region-top')).toBeAttached();

  await page.locator('#project-workspace-tab-search').click();
  await expect(page.locator('#project-workspace-tab-search')).toHaveClass(/active/);
  await expect(page.locator('#querybuilder-basket-area')).toBeVisible();
  await expect(page.locator('.start-search-buttons')).toBeVisible();
  await expect(page.locator('.search-activity-placeholder')).toBeHidden();

  // The review shortcut must select Review instead of the hidden Search pane.
  await page.evaluate(() => {
    const event = $.Event('keydown');
    event.which = 82;
    event.ctrlKey = true;
    event.shiftKey = true;
    $(document).trigger(event);
  });
  await expect(page.locator('#project-workspace-tab-review')).toHaveClass(/active/);
  await expect(page.locator('#project-workspace-pane-search')).toBeVisible();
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

test('keeps the current tab when the review collection is empty', async ({ page }) => {
  await openNavigator(page);

  const edit = page.locator('#project-workspace-tab-edit');
  await edit.click();
  await expect(edit).toHaveClass(/active/);

  await page.locator('#project-workspace-tab-review').click();
  await expect(page.locator('md-gb-snackbar [part="label"]'))
    .toHaveText("An empty collection can't be reviewed, please add some documents.");

  await expect(edit).toHaveClass(/active/);
  await expect(page.locator('#project-workspace-pane-edit')).toBeVisible();
  await expect(page.locator('#project-workspace-tab-review')).not.toHaveClass(/active/);
});

test('hides the workspace header in embedded mode', async ({ page }) => {
  const response = await page.goto('/navigator/embed/item?type=patent&pn=EP0666667A2');
  expect(response?.ok()).toBe(true);
  await page.waitForFunction(() => Boolean(window.navigatorApp?.embeddingController));
  await expect(page.locator('.workspace-header')).toBeHidden();
});

test('persists the fade seen documents feature', async ({ page }) => {
  await openNavigator(page);
  await page.locator('#project-workspace-tab-settings').click();

  const toggle = page.locator('#mode-seen-fade');
  await expect(toggle).not.toBeChecked();
  await page.locator('#mode-seen-fade-button').click();
  await expect(toggle).toBeChecked();
  await expect.poll(() => page.evaluate(() => (
    window.navigatorApp.project.get('mode_fade_seen')
  ))).toBe(true);
});
