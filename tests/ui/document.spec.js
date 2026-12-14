const { test, expect: baseExpect } = require('@playwright/test');

const expect = baseExpect.configure({ timeout: 5_000 });

test.use({ storageState: { cookies: [], origins: [] } });

const OPS_DOCUMENT_PAYLOAD = {
  'ops:world-patent-data': {
    'ops:biblio-search': {
      '@total-result-count': '1',
      'ops:query': { $: 'pn=EP0666667', '@syntax': 'CQL' },
      'ops:range': { '@begin': '1', '@end': '10' },
      'ops:search-result': {
        'exchange-documents': {
          'exchange-document': [
            {
              '@system': 'ops.epo.org',
              '@family-id': '10750037',
              '@country': 'EP',
              '@doc-number': '0666667',
              '@kind': 'A2',
              'bibliographic-data': {
                'publication-reference': {
                  'document-id': [
                    {
                      '@document-id-type': 'docdb',
                      country: { $: 'EP' },
                      'doc-number': { $: '0666667' },
                      kind: { $: 'A2' },
                      date: { $: '19950809' },
                    },
                    {
                      '@document-id-type': 'epodoc',
                      'doc-number': { $: 'EP0666667' },
                      date: { $: '19950809' },
                    },
                  ],
                },
                'application-reference': {
                  '@doc-id': '17109249',
                  'document-id': [
                    {
                      '@document-id-type': 'docdb',
                      country: { $: 'EP' },
                      'doc-number': { $: '95300331' },
                      kind: { $: 'A' },
                      date: { $: '19950119' },
                    },
                    {
                      '@document-id-type': 'epodoc',
                      'doc-number': { $: 'EP19950300331' },
                      date: { $: '19950119' },
                    },
                  ],
                },
                'invention-title': [
                  {
                    $: 'Performance and status monitoring in a computer network.',
                    '@lang': 'en',
                  },
                ],
                'references-cited': {
                  citation: [
                    {
                      nplcit: {
                        text: {
                          $: 'DATABASE WPI Week 200923, Derwent World Patents Index; AN 2009-E71413, XP002801688',
                        },
                      },
                    },
                  ],
                },
              },
              abstract: { '@lang': 'en', p: { $: 'Abstract text.' } },
            },
          ],
        },
      },
    },
  },
};

async function mockOpsDocument(page) {
  await page.route(
    (url) => url.pathname === '/api/ops/published-data/search',
    async (route) => {
      // Let the application layout render before replying, like a real upstream
      // request. The liveview regions must exist before the response arrives.
      await page.waitForSelector('#ops-collection-region', {
        state: 'attached',
      });
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify(OPS_DOCUMENT_PAYLOAD),
      });
    }
  );
}

async function waitForOpsResponse(page, pathnameMatches, action) {
  const [response] = await Promise.all([
    page.waitForResponse(
      (response) =>
        response.request().method() === 'GET' &&
        pathnameMatches(new URL(response.url()).pathname),
      { timeout: 5_000 }
    ),
    action(),
  ]);

  expect(response.ok(), `OPS request failed: ${response.url()}`).toBeTruthy();
  return response;
}

test('keeps document details spinners rotating in place', async ({ page }) => {
  const response = await page.goto('/navigator/');
  expect(response && response.ok()).toBeTruthy();

  const widths = await page.evaluate(() => {
    const details = document.createElement('div');
    details.className = 'tab-content document-details';
    details.innerHTML = `
      <div class="tab-pane fade active show">
        <i class="document-details-spinner glyphicon glyphicon-refresh glyphicon-spin"></i>
      </div>`;
    document.body.append(details);

    const pane = details.querySelector('.tab-pane');
    const spinner = details.querySelector('.document-details-spinner');
    const result = { pane: pane.offsetWidth, spinner: spinner.offsetWidth };
    details.remove();
    return result;
  });

  // A stretched flex item would rotate around the pane center, not its own.
  expect(widths.spinner).toBeLessThan(widths.pane / 2);
});

test('keeps documents with a full publication cycle within the viewport', async ({ page }) => {
  await mockOpsDocument(page);

  const response = await page.goto('/navigator/view/pn/EP0666667A2');
  expect(response && response.ok()).toBeTruthy();

  const entry = page.locator('.ops-collection-entry');
  await expect(entry.locator('.document-title')).toContainText('EP0666667A2');

  const fullCycle = entry
    .locator('.dl-horizontal-biblio dd')
    .filter({ hasText: 'EP0666667A2' });
  await expect(fullCycle).toBeVisible();

  const layout = await page.evaluate(() => ({
    viewport: window.innerWidth,
    scrollWidth: document.documentElement.scrollWidth,
  }));
  expect(layout.scrollWidth).toBeLessThanOrEqual(layout.viewport);
});

test('keeps the document header menu icon neutral', async ({ page }) => {
  await mockOpsDocument(page);

  const response = await page.goto('/navigator/view/pn/EP0666667A2');
  expect(response && response.ok()).toBeTruthy();

  const entry = page.locator('.ops-collection-entry');
  await expect(entry.locator('.document-title')).toContainText('EP0666667A2');

  const menu = entry.locator('.btn-menu');
  await expect(menu).toHaveCSS('color', 'rgb(51, 51, 51)');
  await expect(menu.locator('.glyphicon')).toHaveCSS('color', 'rgb(51, 51, 51)');
});

test('links non-patent literature citations to Crossref metadata search', async ({ page }) => {
  await mockOpsDocument(page);

  const response = await page.goto('/navigator/view/pn/EP0666667A2');
  expect(response && response.ok()).toBeTruthy();

  const link = page.locator(
    '.ops-collection-entry a[href^="https://search.crossref.org/search/works?"]'
  );
  await expect(link).toBeVisible();

  const url = new URL(await link.getAttribute('href'));
  expect(url.origin + url.pathname).toBe('https://search.crossref.org/search/works');
  expect(url.searchParams.get('q')).toBe(
    'DATABASE WPI Week 200923, Derwent World Patents Index; AN 2009-E71413, XP002801688'
  );
});

test('navigates document details for EP666666', async ({ page }) => {

  var ops_credentials_present = process.env.OPS_API_CONSUMER_KEY && process.env.OPS_API_CONSUMER_SECRET;
  test.skip(!ops_credentials_present, 'No OPS credentials provided');

  test.setTimeout(30_000);

  const response = await page.goto('/navigator/');
  expect(response && response.ok()).toBeTruthy();
  await expect(page.locator('#querybuilder-area')).toBeVisible();
  await page.waitForFunction(() => Boolean(window.navigatorApp?.project));

  // Numberlist mode selects OPS for the document search.
  await page
    .locator('#querybuilder-flavor-chooser [data-value="numberlist"]')
    .click();
  await expect(page.locator('#datasource label[data-value="ops"]')).toBeVisible();
  await expect(page.locator('#numberlist')).toBeVisible();
  await page.locator('#numberlist').fill('EP666666');

  const searchResponse = await waitForOpsResponse(
    page,
    (path) => path === '/api/ops/published-data/search',
    () => page.getByRole('button', { name: 'Start search', exact: true }).click()
  );
  const expression = new URL(searchResponse.url()).searchParams.get('expression');
  expect(expression).toMatch(/EP0?666666/i);

  // OPS may include the leading zero and a kind code in the displayed number.
  const document = page.locator(
    '.ops-collection-entry:is([data-document-number^="EP0666666"], ' +
      '[data-document-number^="EP666666"])'
  );
  await expect(document).toHaveCount(1);
  await expect(document.locator('.document-title')).toBeVisible();

  const button = (type) =>
    document.locator(`.document-details-chooser button[data-details-type="${type}"]`);
  const panel = (type) =>
    document.locator(
      `.document-details > [id^="document-details-${type}-container-"]`
    );

  await expect(button('biblio')).toHaveClass(/\bactive\b/);
  await expect(panel('biblio')).toBeVisible();

  for (const type of ['description', 'claims']) {
    await expect(button(type)).toBeVisible();

    await waitForOpsResponse(
      page,
      (path) => path.startsWith('/api/ops/') && path.endsWith(`/${type}`),
      () => button(type).click()
    );

    await expect(button(type)).toHaveClass(/\bactive\b/);
    await expect(panel(type)).toBeVisible();

    // The source label and a nonempty paragraph exclude the fallback message.
    await expect(
      panel(type).locator('[data-area="text"]:visible .datasource-label')
    ).toHaveText('EPO/OPS');
    await expect(
      panel(type)
        .locator('[data-area="text"]:visible .keyword p')
        .filter({ hasText: /\S/ })
        .first()
    ).toBeVisible();
  }

  await expect(panel('description')).toBeHidden();

  await waitForOpsResponse(
    page,
    (path) =>
      path.startsWith('/api/ops/publication/') &&
      path.endsWith('/family/inpadoc'),
    () => button('family').click()
  );

  const family = panel('family');
  await expect(button('family')).toHaveClass(/\bactive\b/);
  await expect(family).toBeVisible();
  await expect(panel('claims')).toBeHidden();

  const compactButton = family.locator('button[data-view-type="compact"]');
  const fullButton = family.locator('button[data-view-type="verbose"]');
  await expect(compactButton).toHaveClass(/\bactive\b/);

  const compactRow = family
    .locator('#ops-family-compact-collection tbody tr')
    .filter({ has: page.locator('a.anchor-pdf') })
    .first();
  await expect(compactRow).toBeVisible();
  await expect(compactRow.locator('td').nth(1)).toContainText(/[A-Z]{2}.*\d{3}/);

  await waitForOpsResponse(
    page,
    (path) =>
      path.startsWith('/api/ops/publication/') &&
      path.endsWith('/family/inpadoc'),
    () => fullButton.click()
  );

  await expect(fullButton).toHaveClass(/\bactive\b/);
  await expect(compactButton).not.toHaveClass(/\bactive\b/);
  const fullRow = family
    .locator('#ops-family-verbose-verbose-collection tbody tr')
    .first();
  await expect(fullRow).toBeVisible();
  await expect(fullRow.locator('td').nth(1)).toContainText(/[A-Z]{2}.*\d{3}/);

  await button('biblio').click();
  await expect(button('biblio')).toHaveClass(/\bactive\b/);
  await expect(panel('biblio')).toBeVisible();
  await expect(family).toBeHidden();
});
