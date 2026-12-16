// (c) 2014-2026 Andreas Motl <andreas.motl@ip-tools.org>
// Exercise the result-number crawler panel.
const { test, expect } = require('../../coverage.fixture');
const { open_modules } = require('../support');

test.use({ storageState: { cookies: [], origins: [] } });

test('collects result numbers through the crawler panel', async ({ page }) => {
  await page.route(
    (url) => url.pathname.startsWith('/api/ops/published-data/crawl/pub-number'),
    (route) => route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        'ops:world-patent-data': {
          'ops:biblio-search': {
            'ops:search-result': {
              'publication-numbers': ['EP1000000A1', 'EP1000000B1'],
            },
          },
        },
      }),
    })
  );

  await open_modules(page);
  await page.evaluate(() => {
    navigatorApp.queryBuilderView.check_validity = () => true;
    navigatorApp.metadata.set({
      datasource: 'ops',
      query_origin: { expression: 'pn=EP1' },
      query_data: {},
      filter: {},
    });
    navigatorApp.metadata.trigger('metadataview:setup_ui');
    $('#fetch-result-numbers-action').trigger('click');
  });

  // Wait for Bootstrap to finish opening the modal. Otherwise the next click
  // replaces the region while the first show transition is still pending, and
  // Bootstrap re-appends the detached dialog to `<body>` when it completes.
  const dialog = page.getByRole('dialog');
  await expect(dialog).toBeVisible();
  await expect(dialog.locator('#result-content')).toHaveValue(
    'EP1000000A1\nEP1000000B1'
  );

  await page.evaluate(() => {
    navigatorApp.metadata.trigger('metadataview:setup_ui');
    $('#fetch-result-numbers-no-kindcodes-action').trigger('click');
  });
  await expect(dialog.locator('#result-content')).toHaveValue('EP1000000');

  const messages = await page.evaluate(() => {
    const calls = [];
    const original_notify = navigatorApp.ui.notify;
    const original_message = navigatorApp.ResultNumbersView;
    navigatorApp.ui.notify = (message) => calls.push(message);
    navigatorApp.metadata.set('query_origin', null);
    $('#fetch-result-numbers-action').trigger('click');
    navigatorApp.metadata.set('datasource', 'missing');
    navigatorApp.metadata.set('query_origin', { expression: 'pn=EP1' });
    $('#fetch-result-numbers-action').trigger('click');
    navigatorApp.ui.notify = original_notify;
    return calls;
  });
  expect(messages).toContain('Empty search criteria');
});
