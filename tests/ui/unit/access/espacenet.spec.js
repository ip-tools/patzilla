// (c) 2014-2026 Andreas Motl <andreas.motl@ip-tools.org>
// Exercise Espacenet data source adapters.
const { test, expect } = require('../../coverage.fixture');
const { open_modules } = require('../support');

test.use({ storageState: { cookies: [], origins: [] } });

test('queries Espacenet fulltext endpoints', async ({ page }) => {
  await page.route(
    (url) => /^\/api\/(espacenet|depatisconnect)\/[^/]+\/(claims|description|abstract)$/.test(url.pathname),
    (route) => {
      const pathname = new URL(route.request().url()).pathname;
      route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          xml: `<document>${pathname}</document>`,
          lang: pathname.includes('espacenet') ? 'EN' : 'DE',
        }),
      });
    }
  );

  await open_modules(page);
  const result = await page.evaluate(async () => {
    const require = window.__webpackRequire;
    const { EspacenetFulltext } = require('../../../patzilla-ui/access/epo-espacenet.js');
    const espacenet = new EspacenetFulltext('EP1234567A1');

    return {
      datasource: espacenet.get_datasource_label(),
      claims: await espacenet.get_claims(),
      description: await espacenet.get_description(),
      abstract: await espacenet.get_abstract('de'),
    };
  });

  expect(result.datasource).toBe('EPO/Espacenet');
  expect(result.claims.lang).toBe('EN');
  expect(result.claims.html).toContain('/claims');
  expect(result.description.html).toContain('/description');
  expect(result.abstract.lang).toBe('DE');
});

test('reports Espacenet fulltext failures', async ({ page }) => {
  await page.route(
    (url) => /^\/api\/(espacenet|depatisconnect)\//.test(url.pathname),
    (route) => route.fulfill({
      status: 500,
      contentType: 'application/json',
      body: JSON.stringify({}),
    })
  );

  await open_modules(page);
  const result = await page.evaluate(async () => {
    const require = window.__webpackRequire;
    const { EspacenetFulltext } = require('../../../patzilla-ui/access/epo-espacenet.js');
    const espacenet = new EspacenetFulltext('EP0000000A1');

    return {
      claims: await espacenet.get_claims(),
      description: await espacenet.get_description(),
      abstract: await espacenet.get_abstract().then(
        () => null,
        (error) => error
      ),
    };
  });

  expect(result.claims.html).toBe('No data available');
  expect(result.description.html).toBe('No data available');
  expect(result.abstract.html).toBe('No data available');
});
