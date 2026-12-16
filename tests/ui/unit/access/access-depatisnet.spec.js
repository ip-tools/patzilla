// (c) 2014-2026 Andreas Motl <andreas.motl@ip-tools.org>
// Exercise DEPATISconnect data source adapters.
const { test, expect } = require('../../coverage.fixture');
const { open_modules } = require('../support');

test.use({ storageState: { cookies: [], origins: [] } });

test('queries DEPATISconnect fulltext endpoints', async ({ page }) => {
  await page.route(
    (url) => /^\/api\/depatisconnect\/[^/]+\/(claims|description|abstract)$/.test(url.pathname),
    (route) => {
      const pathname = new URL(route.request().url()).pathname;
      route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          xml: `<document>${pathname}</document>`,
          lang: 'DE',
        }),
      });
    }
  );

  await open_modules(page);
  const result = await page.evaluate(async () => {
    const require = window.__webpackRequire;
    const { DepatisConnectFulltext } = require('../../../patzilla-ui/access/depatisnet.js');
    const depatisnet = new DepatisConnectFulltext('DE1234567A1');

    return {
      datasource: depatisnet.get_datasource_label(),
      claims: await depatisnet.get_claims(),
      description: await depatisnet.get_description(),
      abstract: await depatisnet.get_abstract('de'),
    };
  });

  expect(result.datasource).toBe('DPMA/DEPATISnet');
  expect(result.claims.lang).toBe('DE');
  expect(result.description.html).toContain('/description');
  expect(result.abstract.html).toContain('/abstract');
});

test('reports DEPATISconnect fulltext failures', async ({ page }) => {
  await page.route(
    (url) => /^\/api\/depatisconnect\//.test(url.pathname),
    (route) => route.fulfill({
      status: 500,
      contentType: 'application/json',
      body: JSON.stringify({}),
    })
  );

  await open_modules(page);
  const result = await page.evaluate(async () => {
    const require = window.__webpackRequire;
    const { DepatisConnectFulltext } = require('../../../patzilla-ui/access/depatisnet.js');
    const depatisnet = new DepatisConnectFulltext('DE0000000A1');

    return {
      claims: await depatisnet.get_claims(),
      description: await depatisnet.get_description(),
      abstract: await depatisnet.get_abstract().then(
        () => null,
        (error) => error
      ),
    };
  });

  expect(result.claims.html).toBe('No data available');
  expect(result.description.html).toBe('No data available');
  expect(result.abstract.html).toBe('No data available');
});
