// (c) 2014-2026 Andreas Motl <andreas.motl@ip-tools.org>
// Exercise bibliographic family views.
const { test, expect } = require('../../coverage.fixture');
const { open_modules } = require('../support');

test.use({ storageState: { cookies: [], origins: [] } });

function family_payload() {
  return {
    'ops:world-patent-data': {
      'ops:patent-family': {
        'ops:family-member': [
          {
            '@family-id': '1',
            'publication-reference': {
              'document-id': [
                {
                  '@document-id-type': 'docdb',
                  country: { $: 'EP' },
                  'doc-number': { $: '1000000' },
                  kind: { $: 'A1' },
                  date: { $: '20200101' },
                },
              ],
            },
            'exchange-document': {
              '@country': 'EP',
              '@doc-number': '1000000',
              '@kind': 'A1',
              'bibliographic-data': {
                'publication-reference': {
                  'document-id': [
                    {
                      '@document-id-type': 'docdb',
                      country: { $: 'EP' },
                      'doc-number': { $: '1000000' },
                      kind: { $: 'A1' },
                      date: { $: '20200101' },
                    },
                  ],
                },
              },
            },
          },
        ],
      },
    },
  };
}

test('renders compact, verbose, citation, and failed family views', async ({ page }) => {
  const payload = family_payload();
  await page.route(
    (url) => url.pathname.startsWith('/api/ops/publication/') &&
      url.pathname.endsWith('/family/inpadoc'),
    (route) => route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify(payload),
    })
  );

  await open_modules(page);
  const result = await page.evaluate(async () => {
    const details = navigatorApp.document_details;
    const require = window.__webpackRequire;
    const { OpsFamilyCollection } = require('../../../patzilla-ui/access/epo-ops.js');
    const original_fetch = OpsFamilyCollection.prototype.fetch;
    const document = {
      get: (name) => (name === 'datasource' ? 'ops' : undefined),
      get_publication_number: (format) => 'EP1000000A1',
    };
    const container = $(
      '<div><div class="document-details-content"></div></div>'
    ).appendTo('body');

    OpsFamilyCollection.prototype.fetch = function () {
      return {
        then: (callback) => {
          callback();
          return { fail: () => {} };
        },
        fail: () => {},
      };
    };

    details.display_family(document, container, 'compact');
    const compact = container.find('.document-details-content').html();
    details.display_family(document, container, 'verbose');
    const verbose = container.find('.document-details-content').html();
    details.display_family(document, container, 'citations');
    const citations = container.find('.document-details-content').html();
    details.display_family(document, container, 'unknown');
    const unknown = container.find('.document-details-content').html();

    OpsFamilyCollection.prototype.fetch = function () {
      return {
        then: () => ({ fail: (callback) => callback(new Error('family failed')) }),
      };
    };
    details.display_family(document, container, 'compact');
    const failure = container.find('.document-details-content').html();

    OpsFamilyCollection.prototype.fetch = original_fetch;
    container.remove();
    return { compact, verbose, citations, unknown, failure };
  });

  expect(result.compact.length).toBeGreaterThan(0);
  expect(result.verbose.length).toBeGreaterThan(0);
  expect(result.citations.length).toBeGreaterThan(0);
  expect(result.unknown).toBe('');
  expect(result.failure).toContain('No family information available');
});
