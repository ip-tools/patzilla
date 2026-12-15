// (c) 2014-2026 Andreas Motl <andreas.motl@ip-tools.org>
const { test, expect } = require('../coverage.fixture');

// Each test gets a clean browser context, including a new localforage database.
test.use({ storageState: { cookies: [], origins: [] } });

const SORTS = {
  applicationDate: { field: 'ad', label: 'Application date' },
  reclassifiedIpc: { field: 'mcsf', label: 'Reclassified IPC (MCD)' },
};

const SEARCH_PATH = '/api/depatisnet/published-data/search';

async function mockNumberlistNormalization(page, result) {
  const requests = [];

  await page.route(
    (url) =>
      url.pathname === '/api/util/numberlist' &&
      url.searchParams.get('normalize') === 'true',
    async (route) => {
      requests.push(route.request().postData());
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({ 'numbers-normalized': result }),
      });
    }
  );

  return requests;
}

async function normalizeNumberlist(page, numberlist) {
  await page
    .locator('#querybuilder-flavor-chooser [data-value="numberlist"]')
    .click();
  await expect(page.locator('#numberlist')).toBeVisible();
  await page.locator('#numberlist').fill(numberlist);

  await page.locator('#querybuilder-numberlist-actions').click();
  await page.locator('#btn-numberlist-normalize').click();
}

async function openQueryBuilder(page) {
  const response = await page.goto('/navigator/');
  expect(response && response.ok()).toBeTruthy();

  await expect(page.locator('#querybuilder-area')).toBeVisible();

  // Project activation is asynchronous. History requires an active project.
  await page.waitForFunction(() => Boolean(window.navigatorApp?.project));

  const dpma = page.locator('#datasource label[data-value="depatisnet"]');
  await expect(dpma).toBeVisible();

  if (!(await page.locator('#datasource-depatisnet').isChecked())) {
    await dpma.click();
  }

  await expect(page.locator('#querybuilder-modifier-elements')).toBeAttached();
  await expect(page.locator('#querybuilder-modifier-flyout')).toBeHidden();
}

async function openSearchModifiers(page) {
  const flyout = page.locator('#querybuilder-modifier-flyout');
  if (await flyout.isVisible()) {
    return;
  }

  await page.locator('.search-more-dropdown').click();
  await page.locator('#btn-query-modifiers').click();
  await expect(flyout).toBeVisible();
}

async function chooseSortField(page, sort) {
  await openSearchModifiers(page);

  const selection = page.locator(
    '#sort-field-chooser + .select2 .select2-selection'
  );

  await selection.click();
  await page.getByRole('option', { name: sort.label, exact: true }).click();
  await expect(page.locator('#sort-field-chooser')).toHaveValue(sort.field);
}

async function expectSort(page, sort, order) {
  const field = page.locator('#sort-field-chooser');
  const icon = page.locator('#sort-order-chooser i');

  if (!sort) {
    await expect(field).toHaveValue('');
    await expect(icon).toHaveClass(/glyphicon-resize-vertical/);
    return;
  }

  await expect(field).toHaveValue(sort.field);
  await expect(
    page.locator('#sort-field-chooser + .select2 .select2-selection__rendered')
  ).toContainText(sort.label);

  const iconClass =
    order === 'asc'
      ? /glyphicon-sort-by-alphabet(?:\s|$)/
      : /glyphicon-sort-by-alphabet-alt(?:\s|$)/;

  await expect(icon).toHaveClass(iconClass);
}

async function submitSearch(page) {
  const [response] = await Promise.all([
    page.waitForResponse((response) => {
      const request = response.request();
      return (
        new URL(response.url()).pathname === SEARCH_PATH &&
        request.method() === 'POST'
      );
    }),
    page.getByRole('button', { name: 'Start search', exact: true }).click(),
  ]);

  expect(response.ok()).toBeTruthy();

  return new URLSearchParams(response.request().postData() || '');
}

function expectRequestSorting(params, sort, order) {
  const fieldKey = 'query_data[sorting][field]';
  const orderKey = 'query_data[sorting][order]';

  if (!sort) {
    expect(
      [...params.keys()].filter((key) => key.startsWith('query_data[sorting]'))
    ).toEqual([]);
    return;
  }

  expect(params.getAll(fieldKey)).toEqual([sort.field]);
  expect(params.getAll(orderKey)).toEqual([order]);
}

async function waitForHistoryEntry(page, flavor, sort, order) {
  // Read application state only to wait for the asynchronous history save.
  // The test does not replace the project or history implementation.
  await expect
    .poll(
      () =>
        page.evaluate(
          ({ flavor, field, order }) => {
            const queries = window.navigatorApp?.project?.get('queries');
            return Boolean(
              queries &&
                queries.some((query) => {
                  const data = query.get('query_data') || {};
                  const sorting = data.sorting;
                  return (
                    query.get('flavor') === flavor &&
                    (field
                      ? sorting?.field === field && sorting?.order === order
                      : !sorting)
                  );
                })
            );
          },
          { flavor, field: sort?.field || null, order }
        ),
      { message: 'The search should be saved to the active project history' }
    )
    .toBe(true);
}

async function restoreHistoryEntry(page, marker, sort, order) {
  await page.locator('#btn-query-history').click();

  const entry = page
    .locator('.select2-results__option:visible')
    .filter({ hasText: marker });

  await expect(entry).toHaveCount(1);
  if (sort) {
    await expect(entry).toContainText(`${sort.field}:${order}`);
  }

  await entry.click();
}

test.beforeEach(async ({ page }) => {
  // This synthetic successful response records the query without fetching
  // publication details from OPS. It does not simulate the real DPMA service.
  await page.route(`**${SEARCH_PATH}*`, async (route) => {
    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        meta: {
          navigator: { count_total: 0, count_page: 0, max_hits: 1000, limit: 10 },
        },
        details: [],
      }),
    });
  });

  await openQueryBuilder(page);
});

test('switches query modes and clears Standard form values', async ({ page }) => {
  const applicant = page.locator(
    '#querybuilder-comfort-form input[name="applicant"]'
  );

  await applicant.fill('Siemens');
  await page.locator('#querybuilder-comfort-actions').click();
  await page.locator('#btn-comfort-clear').click();
  await expect(applicant).toHaveValue('');

  await page.locator('#querybuilder-flavor-chooser [data-value="cql"]').click();
  await expect(page.locator('#query')).toBeVisible();
  await expect(page.locator('#btn-query-history')).toBeVisible();

  await page
    .locator('#querybuilder-flavor-chooser [data-value="numberlist"]')
    .click();
  await expect(page.locator('#numberlist')).toBeVisible();
  await expect(page.locator('#cql-history-chooser')).toBeHidden();

  await page
    .locator('#querybuilder-flavor-chooser [data-value="comfort"]')
    .click();
  await expect(applicant).toBeVisible();
  await expect(page.locator('#btn-query-history')).toBeVisible();
});

test('leaves zoomed fulltext when clicking the active Standard tab', async ({ page }) => {
  const fulltext = page.locator(
    '#querybuilder-comfort-form input[name="fulltext"]'
  );
  const zoomed = page.locator('#fulltext-zoomed');

  await page.locator('.add-on-zoom').click();
  await expect(zoomed).toBeVisible();
  await expect(fulltext).toBeHidden();

  await page.locator('#fulltext-zoomed textarea').fill('rohr or tube');
  await page
    .locator('#querybuilder-flavor-chooser [data-value="comfort"]')
    .click();

  await expect(zoomed).toBeHidden();
  await expect(fulltext).toBeVisible();
  await expect(fulltext).toHaveValue('rohr or tube');
});

test('selects and clears order modifiers', async ({ page }) => {
  await openSearchModifiers(page);
  const first = page.locator('#mode-order-first-pub');
  const recent = page.locator('#mode-order-recent-pub');
  const firstLabel = page.locator('label[for="mode-order-first-pub"]');
  const recentLabel = page.locator('label[for="mode-order-recent-pub"]');

  await firstLabel.click();
  await expect(first).toBeChecked();
  await expect(recent).not.toBeChecked();

  await recentLabel.click();
  await expect(recent).toBeChecked();
  await expect(first).not.toBeChecked();

  // Clicking the active option clears the group.
  await recentLabel.click();
  await expect(recent).not.toBeChecked();
  await expect(first).not.toBeChecked();
});

test('clears order modifiers when resetting the form', async ({ page }) => {
  await openSearchModifiers(page);
  const first = page.locator('#mode-order-first-pub');
  const recent = page.locator('#mode-order-recent-pub');

  await page.locator('label[for="mode-order-first-pub"]').click();
  await expect(first).toBeChecked();

  await page.evaluate(() => {
    window.navigatorApp.queryBuilderView.clear_common_form_data();
  });
  await expect(first).not.toBeChecked();
  await expect(recent).not.toBeChecked();

  await page.locator('label[for="mode-order-recent-pub"]').click();
  await page.evaluate(() => {
    window.navigatorApp.queryBuilderView.set_common_form_data({ modifiers: {} });
  });
  await expect(first).not.toBeChecked();
  await expect(recent).not.toBeChecked();
});

test('clears an active family modifier on re-click', async ({ page }) => {
  await openSearchModifiers(page);
  const remove = page.locator('#family-mode-remove');
  const replace = page.locator('#family-mode-replace');
  const removeLabel = page.locator('label[for="family-mode-remove"]');
  const replaceLabel = page.locator('label[for="family-mode-replace"]');

  await removeLabel.click();
  await expect(remove).toBeChecked();

  // Mouse: clicking the active option clears the group.
  await removeLabel.click();
  await expect(remove).not.toBeChecked();
  await expect(replace).not.toBeChecked();

  // Keyboard: Space on the active radio clears the group.
  await removeLabel.click();
  await remove.focus();
  await page.keyboard.press('Space');
  await expect(remove).not.toBeChecked();

  // Selecting another option still replaces the active one.
  await removeLabel.click();
  await replaceLabel.click();
  await expect(replace).toBeChecked();
  await expect(remove).not.toBeChecked();
});

test('switches datasource from the radio input', async ({ page }) => {
  const ops = page.locator('#datasource label[data-value="ops"]');
  const dpma = page.locator('#datasource label[data-value="depatisnet"]');

  // Start from OPS so the keyboard action actually changes the selection.
  await ops.click();
  await expect(page.locator('#datasource-ops')).toBeChecked();
  await expect(page.locator('#datasource-depatisnet')).not.toBeChecked();

  await page.locator('#datasource-depatisnet').focus();
  await page.keyboard.press('Space');

  await expect(dpma).toBeVisible();
  await expect(page.locator('#datasource-ops')).not.toBeChecked();
  await expect(page.locator('#datasource-depatisnet')).toBeChecked();
  expect(await page.evaluate(() => window.navigatorApp.get_datasource())).toBe(
    'depatisnet'
  );
});

test('shows the USPTO wordmark in the datasource chooser', async ({ page }) => {
  const logo = page.locator('#datasource label[data-value="uspto"] img');

  await expect(logo).toHaveAttribute(
    'src',
    '/static/img/icons/uspto-logo-small.png'
  );
  await expect(logo).toHaveAttribute('alt', 'USPTO');
  await expect(logo).toBeVisible();

  // The wordmark keeps its 149:52 aspect ratio at 20 px height.
  expect(await logo.evaluate((img) => img.naturalWidth)).toBe(149);
  const box = await logo.boundingBox();
  expect(Math.round(box.height)).toBe(20);
  expect(box.width).toBeGreaterThan(50);
});

test('initializes the permalink popover after it is shown', async ({ page }) => {
  await page.locator('#querybuilder-flavor-chooser [data-value="cql"]').click();
  await page.locator('#query').fill('pa=Siemens');
  await page.evaluate(() => window.navigatorApp.metadata.dirty(false));

  await page.locator('.search-more-dropdown').click();
  await page.locator('#btn-query-permalink').click();

  const popover = page.locator('.popover.show');
  await expect(popover).toBeVisible();
  await expect(popover.locator('#permalink-copy')).toBeVisible();
  await expect(popover.locator('#permalink-open')).toBeVisible();
  await expect(popover.locator('#permalink-expiration')).toBeVisible();
});

test('opens search modifiers from the more menu and closes them again', async ({
  page,
}) => {
  const flyout = page.locator('#querybuilder-modifier-flyout');
  const toggle = page.locator('#btn-query-modifiers');
  const menu = page.locator('.start-search-buttons .dropdown-menu');

  await expect(flyout).toBeHidden();
  await expect(toggle).toHaveAttribute('aria-expanded', 'false');

  await openSearchModifiers(page);
  await expect(toggle).toHaveAttribute('aria-expanded', 'true');
  await expect(page.locator('#modifier-full-cycle')).toBeAttached();

  // "Search modifiers" is the first action in the utilities menu.
  await page.locator('.search-more-dropdown').click();
  await expect(menu.locator('.dropdown-item').first()).toHaveAttribute(
    'id',
    'btn-query-modifiers'
  );
  await expect(menu.locator('.dropdown-item').first()).toContainText(
    'Search modifiers'
  );

  // Re-opening the utilities menu dismisses the flyout, so the menu stays visible.
  await expect(flyout).toBeHidden();
  await expect(menu).toBeVisible();
  await page.keyboard.press('Escape');
  await expect(menu).toBeHidden();

  // Escape also closes the flyout.
  await openSearchModifiers(page);
  await page.keyboard.press('Escape');
  await expect(flyout).toBeHidden();
  await expect(toggle).toHaveAttribute('aria-expanded', 'false');

  // Clicking outside also dismisses the flyout.
  await openSearchModifiers(page);
  await page.locator('#querybuilder-flavor-chooser [data-value="comfort"]').click();
  await expect(flyout).toBeHidden();

  // The search action lives next to the top pagination, not in the query builder.
  await expect(
    page.locator('.search-pager-toolbar .btn-query-perform')
  ).toHaveCount(1);
  await expect(page.locator('#querybuilder-area .btn-query-perform')).toHaveCount(
    0
  );
});

test('replaces and clears a sort field and cycles the direction', async ({
  page,
}) => {
  await chooseSortField(page, SORTS.applicationDate);
  await expectSort(page, SORTS.applicationDate, 'asc');

  await page.locator('#sort-order-chooser').click();
  await expectSort(page, SORTS.applicationDate, 'desc');

  await page.locator('#sort-order-chooser').click();
  await expect(page.locator('#sort-order-chooser i')).toHaveClass(
    /glyphicon-resize-vertical/
  );

  await page.locator('#sort-order-chooser').click();
  await expectSort(page, SORTS.applicationDate, 'asc');

  await chooseSortField(page, SORTS.reclassifiedIpc);
  await expectSort(page, SORTS.reclassifiedIpc, 'asc');
  await expect(
    page.locator('#sort-field-chooser option:checked')
  ).toHaveCount(1);

  await page
    .locator('#sort-field-chooser + .select2 .select2-selection__clear')
    .click();
  await expect(page.locator('#sort-field-chooser')).toHaveValue('');
});

const historyCases = [
  { name: 'application date ascending', sort: SORTS.applicationDate, order: 'asc' },
  { name: 'reclassified IPC descending', sort: SORTS.reclassifiedIpc, order: 'desc' },
  { name: 'no sorting', sort: null, order: null },
];

test.describe('numberlist normalization', () => {
  test('keeps invalid numbers visible in a warning', async ({ page }) => {
    const invalid = [
      '<img src=x onerror="window.__xss = true">',
      'not-a-number',
    ];
    const requests = await mockNumberlistNormalization(page, {
      valid: ['EP1000000A1', 'US7654321B2'],
      invalid,
    });

    const numberlist = [
      'EP1000000A1',
      'broken',
      'US7654321B2',
      'not-a-number',
    ].join('\n');
    await normalizeNumberlist(page, numberlist);

    await expect(page.locator('#numberlist')).toHaveValue(
      'EP1000000A1\nUS7654321B2'
    );

    const warning = page.locator(
      '#info-area .numberlist-normalization-warning'
    );
    await expect(warning).toBeVisible();
    await expect(warning).toContainText('2 invalid values');

    // Invalid values are rendered as text instead of markup.
    const values = warning.locator('pre');
    await expect(values).toContainText(invalid[0]);
    await expect(values).toContainText(invalid[1]);
    await expect(values.locator('img')).toHaveCount(0);
    expect(await values.innerHTML()).toContain('&lt;img');

    expect(requests).toEqual([numberlist]);
  });

  test('shows all invalid numbers when no number is valid', async ({ page }) => {
    await mockNumberlistNormalization(page, {
      valid: [],
      invalid: ['foo', 'bar'],
    });

    await normalizeNumberlist(page, 'foo\nbar');

    await expect(page.locator('#numberlist')).toHaveValue('');

    const warning = page.locator(
      '#info-area .numberlist-normalization-warning'
    );
    await expect(warning).toBeVisible();
    await expect(warning).toContainText('2 invalid values');
    await expect(warning.locator('pre')).toContainText('foo');
    await expect(warning.locator('pre')).toContainText('bar');
  });

  test('keeps success behavior when all numbers are valid', async ({ page }) => {
    await mockNumberlistNormalization(page, {
      valid: ['EP1000000A1'],
      invalid: [],
    });

    await normalizeNumberlist(page, ' EP1000000A1 ');

    await expect(page.locator('#numberlist')).toHaveValue('EP1000000A1');
    await expect(
      page.locator('#info-area .numberlist-normalization-warning')
    ).toHaveCount(0);
    await expect
      .poll(() =>
        page.evaluate(
          () =>
            document.querySelector('.snackbar-widget md-gb-snackbar')
              ?.labelText
        )
      )
      .toBe('Successfully normalized patent numbers.');
  });
});

for (const flavor of ['comfort', 'cql']) {
  for (const { name, sort, order } of historyCases) {
    test(`${flavor} history restores ${name}`, async ({ page }) => {
      const marker = 'SIEMENS';
      const applicant = page.locator(
        '#querybuilder-comfort-form input[name="applicant"]'
      );
      const expression = page.locator('#query');

      if (flavor === 'comfort') {
        await applicant.fill(marker);
      } else {
        await page.locator('#querybuilder-flavor-chooser [data-value="cql"]').click();
        await expect(expression).toBeVisible();
        await expression.fill(`pa=${marker}`);
      }

      if (sort) {
        await chooseSortField(page, sort);
        if (order === 'desc') {
          await page.locator('#sort-order-chooser').click();
        }
        await expectSort(page, sort, order);
      }

      const originalRequest = await submitSearch(page);
      expectRequestSorting(originalRequest, sort, order);
      await waitForHistoryEntry(page, flavor, sort, order);

      // Change both the query and the sorting before restoring the entry.
      if (flavor === 'comfort') {
        await applicant.fill('Changed');
      } else {
        await expression.fill('pa=Changed');
      }

      const replacement =
        sort?.field === SORTS.applicationDate.field
          ? SORTS.reclassifiedIpc
          : SORTS.applicationDate;
      await chooseSortField(page, replacement);

      await restoreHistoryEntry(page, marker, sort, order);
      await expectSort(page, sort, order);

      if (flavor === 'comfort') {
        await expect(applicant).toHaveValue(marker);
      } else {
        await expect(expression).toHaveValue(`pa=${marker}`);
      }

      const restoredRequest = await submitSearch(page);
      expectRequestSorting(restoredRequest, sort, order);
    });
  }
}
