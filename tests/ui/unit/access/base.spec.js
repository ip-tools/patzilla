// (c) 2014-2026 Andreas Motl <andreas.motl@ip-tools.org>
// Exercise generic data source helpers.
const { test, expect } = require('../../coverage.fixture');
const { open_modules } = require('../support');

test.use({ storageState: { cookies: [], origins: [] } });

test('exercises generic data source search and crawler helpers', async ({ page }) => {
  await open_modules(page);
  const result = await page.evaluate(async () => {
    const require = window.__webpackRequire;
    const { DatasourceSearch, DatasourceCrawler, GenericExchangeDocument } =
      require('../../../patzilla-ui/access/base.js');
    const { patent_number_strip_kindcode, split_patent_number } =
      require('../../../patzilla-ui/navigator/util/patentnumbers.js');

    const search = new DatasourceSearch();
    const search_results = {};
    search.fetch = function (options) {
      search_results.parameters = options.data;
      options.success(search, {}, {
        xhr: {
          getResponseHeader: (name) =>
            name === 'X-PatZilla-Query-Keywords' ? '["backend"]' : null,
        },
      });
      return 'fetched';
    };
    const outcome = search.perform(
      { expression: 'pn=EP1', filter: '' },
      { keywords: '["comfort"]' }
    );

    const failing = new DatasourceSearch();
    failing.fetch = function (options) {
      options.error(failing, {
        status: 500,
        statusText: 'Internal Server Error',
        responseText: '',
        responseJSON: null,
        getResponseHeader: () => null,
      });
    };
    failing.perform({ expression: 'pn=EP1', filter: '' }, {});

    const decode = {
      valid: search.decode_header_json('["alpha", "beta"], ["alpha", "beta"]'),
      empty: search.decode_header_json(''),
      blank: search.decode_header_json('[]'),
    };

    const crawler = new DatasourceCrawler({
      datasource: 'ops',
      constituents: 'pub-number',
      query: { expression: 'pn=EP1', filter: '' },
      query_data: { foo: 'bar' },
      filter: { strip_kindcodes: true },
    });
    const original_ajax = $.ajax;
    let crawler_request;
    $.ajax = function (options) {
      crawler_request = options;
      return {
        then: function (callback) {
          callback({ numbers: ['EP1A1', 'EP1B1', 'EP1A1'] });
          return { catch: function () {} };
        },
      };
    };
    const crawler_result = await crawler.start();
    $.ajax = original_ajax;
    const crawler_numbers = crawler.decode_numberlist({ numbers: ['EP1A1', 'EP1B1'] });
    const filtered = crawler.apply_filter(['EP1A1', 'EP1B1', 'EP1A1']);

    const generic = new GenericExchangeDocument({
      '@country': 'EP',
      '@doc-number': '42',
      '@kind': 'A1',
    });

    return {
      outcome,
      search_results,
      keywords: search.keywords,
      decode,
      crawler_request_url: crawler_request.url,
      crawler_result,
      crawler_numbers,
      filtered,
      generic: {
        datasource: generic.get_datasource_label(),
        unique_key: generic.get_unique_key(),
        patent_number: generic.get_patent_number(),
        document_id: generic.get_document_id(),
        document_number: generic.get_document_number(),
        publication_number: generic.get_publication_number(),
        application_number: generic.get_application_number(),
        full_cycle: generic.get_full_cycle(),
        full_cycle_numbers: generic.get_full_cycle_numbers(),
        publication_reference: generic.get_publication_reference(),
        application_reference: generic.get_application_reference(),
        citation_button: generic.get_citations_environment_button(),
        citations: generic.get_patent_citation_list(),
        titles: generic.get_title_list(),
        abstract: generic.get_abstract_list(),
        applicants: generic.get_applicants(),
        inventors: generic.get_inventors(),
        schemes: generic.get_classification_schemes(),
        classifications: generic.get_classifications(),
        priorities: generic.get_priority_claims(),
        application_references: generic.get_application_references(),
        has_citations: generic.has_citations(),
        citing: generic.get_citing_query(),
        same: generic.get_same_citations_query(),
        all: generic.get_all_citations_query(),
        items: generic.get_items_query(),
        npl: generic.get_npl_citation_list(),
        has_fulltext: generic.has_fulltext(),
        has_full_cycle: generic.has_full_cycle(),
        publication_date: generic.get_publication_date(),
        application_date: generic.get_application_date(),
        enriched: generic.enrich_links(),
        enriched_link: generic.enrich_link(),
      },
      strip: [
        patent_number_strip_kindcode('EP1234567A1'),
        patent_number_strip_kindcode('DE000B0012324MAZ'),
      ],
      split: [
        split_patent_number('EP1234567A1'),
        split_patent_number('invalid'),
      ],
    };
  });

  expect(result.outcome).toBe('fetched');
  expect(result.search_results.parameters).toContain('expression=pn%3DEP1');
  expect(result.keywords).toEqual(['comfort', 'backend']);
  expect(result.decode.valid).toEqual(['alpha', 'beta']);
  expect(result.decode.empty).toBeUndefined();
  expect(result.decode.blank).toEqual([]);
  expect(result.crawler_request_url).toContain('/api/ops/published-data/crawl/pub-number');
  expect(result.crawler_request_url).toContain('expression=pn%3DEP1');
  expect(result.crawler_request_url).toContain('query_data%5Bfoo%5D=bar');
  expect(result.crawler_result).toEqual(['EP1']);
  expect(result.crawler_numbers).toEqual(['EP1A1', 'EP1B1']);
  expect(result.filtered).toEqual(['EP1']);
  expect(result.generic.patent_number).toBe('EP42A1');
  expect(result.generic.document_id.fullnumber).toBe('EP42A1');
  expect(result.generic.full_cycle).toEqual([]);
  expect(result.generic.titles).toEqual([]);
  expect(result.generic.schemes).toEqual([]);
  expect(result.generic.has_citations).toBeFalsy();
  expect(result.generic.has_fulltext).toBeFalsy();
  expect(result.generic.has_full_cycle).toBeFalsy();
  expect(result.strip).toEqual(['EP1234567', 'DE000B0012324']);
  expect(result.split[0]).toMatchObject({ country: 'EP', number: '1234567A1', kind: '' });
  expect(result.split[1]).toEqual({});
});
