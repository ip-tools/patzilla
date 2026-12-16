// (c) 2014-2026 Andreas Motl <andreas.motl@ip-tools.org>
// Exercise Google Patents data source helpers.
const { test, expect } = require('../../coverage.fixture');
const { open_modules } = require('../support');

test.use({ storageState: { cookies: [], origins: [] } });

test('exercises Google Patents search handling', async ({ page }) => {
  await open_modules(page);
  const result = await page.evaluate(() => {
    const require = window.__webpackRequire;
    const { GooglePatentSearch } = require('../../../patzilla-ui/access/google.js');
    const search = new GooglePatentSearch();
    const calls = { lists: [], messages: [], alerts: [] };
    navigatorApp.metadata.set('maximum_results', { google: 1000 });
    search.keywords = ['kw'];

    search.perform = function (query, options) {
      options = options || {};
      calls.query = query;
      return {
        done: function (callback) {
          callback.call(search, { numbers: ['EP1', 'EP2'], hits: 1200 });
        },
      };
    };
    navigatorApp.perform_listsearch = function (options, query, numbers, hits, field, operator) {
      calls.lists.push({ options, query, numbers, hits, field, operator });
      const deferred = $.Deferred();
      deferred.resolve();
      return deferred.promise();
    };
    navigatorApp.propagate_datasource_message = function (message) {
      calls.messages.push(message);
    };
    navigatorApp.ui.user_alert = function (message, kind) {
      calls.alerts.push({ message, kind });
    };

    search.search(
      { datasource: 'google' },
      { expression: 'tx=test', filter: '' },
      { remote_limit: 10, keywords: ['kw'] }
    );
    const metadata_after_search = navigatorApp.metadata.get('keywords');

    const empty = new GooglePatentSearch();
    empty.perform = function () {
      return {
        done: function (callback) {
          callback.call(empty, { numbers: ['EP3'], hits: null });
        },
      };
    };
    empty.search({ datasource: 'google' }, { expression: 'tx=test' }, {});

    return { calls, metadata: metadata_after_search };
  });

  expect(result.calls.lists).toHaveLength(2);
  expect(result.calls.lists[0].numbers).toEqual(['EP1', 'EP2']);
  expect(result.calls.lists[0].hits).toBe(1200);
  expect(result.calls.lists[0].field).toBe('pn');
  expect(result.calls.lists[0].operator).toBe('OR');
  expect(result.calls.messages.length).toBeGreaterThanOrEqual(2);
  expect(result.calls.alerts).toHaveLength(2);
  expect(result.calls.alerts[0].message).toContain('first 1000 results');
  expect(result.calls.alerts[1].message).toContain('Result count unknown');
  expect(result.metadata).toEqual(['kw']);
});
