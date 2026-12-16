// (c) 2014-2026 Andreas Motl <andreas.motl@ip-tools.org>
// Exercise EPO/OPS data source adapters.
const { test, expect } = require('../../coverage.fixture');
const { open_modules } = require('../support');

test.use({ storageState: { cookies: [], origins: [] } });

function ops_payload() {
  const ops_id = (type, country, docnumber, kind, date) => ({
    '@document-id-type': type,
    country: { $: country },
    'doc-number': { $: docnumber },
    kind: { $: kind },
    date: { $: date },
  });

  return {
    '@country': 'EP',
    '@doc-number': '1234567',
    '@kind': 'A1',
    'bibliographic-data': {
      'publication-reference': {
        'document-id': [
          ops_id('docdb', 'EP', '1234567', 'A1', '20200102'),
          ops_id('epodoc', null, 'EP1234567', 'A1', '20200102'),
          ops_id('original', null, '1234567', 'A1', '20200102'),
        ],
      },
      'application-reference': {
        'document-id': [
          ops_id('docdb', 'EP', '19000001', 'A', '20190101'),
          ops_id('epodoc', null, 'EP19123456', 'A', '20190101'),
          ops_id('original', null, '19000001', 'A', '20190101'),
        ],
      },
      'priority-claims': {
        'priority-claim': [
          {
            'document-id': [
              ops_id('epodoc', null, 'US123456', 'A', '20180101'),
              ops_id('original', null, 'US123456', 'A', '20180101'),
            ],
          },
        ],
      },
      'invention-title': [
        { '@lang': 'en', $: 'A test title' },
        { $: 'Untitled default' },
      ],
      'classification-ipc': {
        text: [{ $: 'A01B 1/00' }, { $: 'C07D 401/00' }],
      },
      'classifications-ipcr': {
        'classification-ipcr': [
          { text: { $: 'A01B 1/00 20060101' } },
        ],
      },
      'patent-classifications': {
        'patent-classification': [
          {
            'classification-scheme': { '@scheme': 'CPC' },
            section: { $: 'A' },
            class: { $: '01' },
            subclass: { $: 'B' },
            'main-group': { $: '1' },
            subgroup: { $: '00' },
          },
          {
            'classification-scheme': { '@scheme': 'CPCI' },
            section: { $: 'C' },
            class: { $: '07' },
            subclass: { $: 'D' },
            'main-group': { $: '2' },
            subgroup: { $: '01' },
          },
          {
            'classification-scheme': { '@scheme': 'UC' },
            'classification-symbol': { $: '123/456' },
          },
          {
            'classification-scheme': { '@scheme': 'FI' },
            'classification-symbol': { $: 'FI-1' },
          },
          {
            'classification-scheme': { '@scheme': 'FTERM' },
            'classification-symbol': { $: 'FTERM-1' },
          },
          {
            'classification-scheme': { '@scheme': 'UNKNOWN' },
          },
        ],
      },
      parties: {
        applicants: {
          applicant: [
            {
              '@data-format': 'epodoc',
              '@sequence': '1',
              'applicant-name': { name: { $: 'ACME GmbH [DE]' } },
            },
            {
              '@data-format': 'original',
              '@sequence': '1',
              'applicant-name': { name: { $: 'ACME ORIGINAL' } },
            },
          ],
        },
        inventors: {
          inventor: [
            {
              '@data-format': 'epodoc',
              '@sequence': '1',
              'inventor-name': { name: { $: 'Doe, John [US]' } },
            },
            {
              '@data-format': 'original',
              '@sequence': '1',
              'inventor-name': { name: { $: 'Doe, John' } },
            },
          ],
        },
      },
      'references-cited': {
        citation: [
          {
            patcit: {
              'document-id': [
                ops_id('docdb', 'US', '7654321', 'B2', '20100101'),
                ops_id('epodoc', null, 'US7654321', 'B2', '20100101'),
              ],
            },
          },
          {
            nplcit: {
              text: { $: '- A non-patent literature citation https://example.org' },
            },
          },
          { nplcit: { text: { $: 'Another citation.' } } },
        ],
      },
    },
    abstract: [
      { '@lang': 'de', p: [{ $: 'Zusammenfassung' }] },
      { '@lang': 'en', p: [{ $: 'Abstract' }] },
    ],
    'full-cycle': [{}],
  };
}

test('parses OPS documents, metadata, collections, and fulltext', async ({ page }) => {
  const payload = ops_payload();
  await page.route(
    (url) => /^\/api\/ops\/[^/]+\/(claims|description)$/.test(url.pathname),
    (route) => route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        'ops:world-patent-data': {
          'ftxt:fulltext-documents': {
            'ftxt:fulltext-document': {
              claims: [
                {
                  '@lang': 'EN',
                  claim: { 'claim-text': { $: 'A claim' } },
                },
              ],
              description: {
                '@lang': 'DE',
                p: [{ $: 'Ein Absatz' }],
              },
            },
          },
        },
      }),
    })
  );

  await open_modules(page);
  const result = await page.evaluate(async (document_payload) => {
    const require = window.__webpackRequire;
    const {
      OpsExchangeDocument,
      OpsExchangeDocumentCollection,
      OpsExchangeMetadata,
      OpsFamilyCollection,
      OpsFulltext,
      OpsPublishedDataSearch,
    } = require('../../../patzilla-ui/access/epo-ops.js');
    const { OpsBaseModel } = require('../../../patzilla-ui/access/epo-ops-base.js');
    const { QueryLinkMixin } = require('../../../patzilla-ui/access/util.js');

    const failures = {};
    const call = (name, action) => {
      try {
        return action();
      } catch (error) {
        failures[name] = String(error);
      }
    };

    const document = new OpsExchangeDocument(document_payload);
    Object.assign(document, document_payload);
    document.set('full-cycle', [document]);

    const base = new OpsBaseModel(document_payload);
    const values = {
      datasource: call('datasource', () => document.get_datasource_label()),
      patent_number: call('patent_number', () => document.get_patent_number()),
      document_number: call('document_number', () => document.get_document_number()),
      unique_key: call('unique_key', () => document.get_unique_key()),
      publication_docdb: call('publication_docdb', () => document.get_publication_number('docdb')),
      publication_epodoc: call('publication_epodoc', () => document.get_publication_number('epodoc')),
      application_docdb: call('application_docdb', () => document.get_application_number('docdb')),
      publication_date: call('publication_date', () => document.get_publication_date()),
      application_date: call('application_date', () => document.get_application_date()),
      titles: call('titles', () => document.get_title_list()),
      abstracts: call('abstracts', () => document.get_abstract_list()),
      applicants: call('applicants', () => document.get_applicants()),
      applicants_linked: call('applicants_linked', () => document.get_applicants(true)),
      inventors: call('inventors', () => document.get_inventors()),
      inventors_linked: call('inventors_linked', () => document.get_inventors(true)),
      schemes: call('schemes', () => document.get_classification_schemes()),
      classifications: call('classifications', () => document.get_classifications()),
      classifications_linked: call('classifications_linked', () => document.get_classifications(true)),
      priorities: call('priorities', () => document.get_priority_claims()),
      application_references: call('application_references', () => document.get_application_references()),
      has_citations: call('has_citations', () => document.has_citations()),
      citations: call('citations', () => document.get_patent_citation_list(false, 'docdb')),
      citations_linked: call('citations_linked', () => document.get_patent_citation_list(true, 'epodoc')),
      npl: call('npl', () => document.get_npl_citation_list()),
      citing: call('citing', () => document.get_citing_query()),
      same: call('same', () => document.get_same_citations_query()),
      all: call('all', () => document.get_all_citations_query()),
      items: call('items', () => document.get_items_query(['EP1', 'EP2'], 'pn', 'OR')),
      has_fulltext: call('has_fulltext', () => document.has_fulltext()),
      has_full_cycle: call('has_full_cycle', () => document.has_full_cycle()),
      full_cycle: call('full_cycle', () => document.get_full_cycle()),
      full_cycle_numbers: call('full_cycle_numbers', () => document.get_full_cycle_numbers()),
      base_docdb: call('base_docdb', () => base.get_document_id(document_payload['bibliographic-data'], 'publication', 'docdb')),
      base_epodoc: call('base_epodoc', () => base.get_document_id(document_payload['bibliographic-data'], 'publication', 'epodoc')),
      base_citations: call('base_citations', () => base.get_patent_citation_list(document_payload['bibliographic-data'], false, 'docdb')),
      base_flat: call('base_flat', () => base.flatten_document_id({
        '@document-id-type': 'docdb',
        country: { $: 'EP' },
        'doc-number': { $: '42' },
      })),
      query_link: call('query_link', () => QueryLinkMixin.prototype.enrich_link('Label', 'pn', 'EP 1')),
      query_links: call('query_links', () => QueryLinkMixin.prototype.enrich_links(
        ['EP1', { display: 'EP2', canonical: 'EP2' }], 'pn'
      )),
    };

    const metadata = new OpsExchangeMetadata();
    metadata.set('query_data', { modifiers: { 'full-cycle': true, 'recent-pub': false } });
    metadata.set('page_size', 50);
    metadata.page_size = 50;
    metadata.get_url = metadata.defaults.get_url.bind(metadata);
    metadata.get_url_print = metadata.defaults.get_url_print;
    metadata.get_url_pdf = metadata.defaults.get_url_pdf;
    values.metadata = call('metadata', () => ({
      parameters: metadata.to_parameters(),
      dirty_true: metadata.dirty('true'),
      dirty_false: metadata.dirty(false),
      url: metadata.get_url(),
      url_print: metadata.get_url_print(),
      url_pdf: metadata.get_url_pdf(),
    }));
    metadata.apply_modifiers(['recent-pub', 'first-pub']);
    values.metadata_apply = metadata.get('query_data');
    metadata.resetSomeDefaults(['datasource']);
    values.metadata_reset = metadata.get('datasource');
    metadata.resetToDefaults();
    values.metadata_defaults = metadata.get('page_size');

    const collection_document = new OpsExchangeDocument(document_payload);
    collection_document.set('full-cycle', [collection_document]);
    const collection = new OpsExchangeDocumentCollection([collection_document]);
    collection.models[0].set('__type__', 'ops-placeholder');
    values.collection = {
      numbers: collection.get_document_numbers(),
      placeholders: collection.get_placeholder_document_numbers(),
    };

    const family = new OpsFamilyCollection([], {
      document_number: 'EP1234567',
      constituents: 'biblio',
    });
    values.family = {
      url: family.url(),
      parsed: family.parse({
        'ops:world-patent-data': {
          'ops:patent-family': {
            'ops:family-member': [{ 'publication-reference': {} }],
          },
        },
      }),
    };

    const search = new OpsPublishedDataSearch();
    values.search = search.make_models([
      { '@status': 'invalid result' },
      document_payload,
    ]).map((model) => model.get_patent_number());

    const fulltext = new OpsFulltext('EP1234567A1');
    values.fulltext = {
      datasource: fulltext.get_datasource_label(),
      claims: await fulltext.get_claims(),
      description: await fulltext.get_description(),
      collected: fulltext.collect_fulltext_items(
        [{ '@lang': 'EN', p: [{ $: 'Collected' }] }],
        (item) => item.p
      ),
    };

    return { failures, values };
  }, payload);

  expect(result.failures).toEqual({});
  expect(result.values.datasource).toBe('EPO/OPS');
  expect(result.values.patent_number).toBe('EP1234567A1');
  expect(result.values.publication_epodoc).toBe('EP1234567');
  expect(result.values.application_docdb).toBe('EP19000001A');
  expect(result.values.publication_date).toBe('2020-01-02');
  expect(result.values.application_date).toBe('2019-01-01');
  expect(result.values.titles).toEqual(['[EN] A test title', '[OL] Untitled default']);
  expect(result.values.abstracts).toHaveLength(2);
  expect(result.values.applicants).toHaveLength(1);
  expect(result.values.applicants_linked[0].display).toContain('query-link');
  expect(result.values.inventors).toHaveLength(1);
  expect(result.values.schemes).toContain('CPCNO');
  expect(result.values.classifications.CPC[0]).toBe('A01B1/00');
  expect(result.values.classifications.CPC).toHaveLength(1);
  expect(result.values.classifications.CPCI).toHaveLength(1);
  expect(result.values.classifications.UC).toEqual(['123/456']);
  expect(result.values.classifications.FI).toEqual(['FI-1']);
  expect(result.values.classifications.FTERM).toEqual(['FTERM-1']);
  expect(result.values.priorities).toHaveLength(1);
  expect(result.values.application_references).toContain('(docdb)');
  expect(result.values.has_citations).toBeTruthy();
  expect(result.values.citations).toEqual(['US7654321B2']);
  expect(result.values.citations_linked[0]).toContain('query-link');
  expect(result.values.npl).toHaveLength(2);
  expect(result.values.npl[0]).toContain('search.crossref.org');
  expect(result.values.citing).toBe('ct=EP1234567');
  expect(result.values.same).toBe('ct=US7654321');
  expect(result.values.all).toBe('pn=US7654321');
  expect(result.values.items).toBe('pn=EP1 OR pn=EP2');
  expect(result.values.has_fulltext).toBeTruthy();
  expect(result.values.has_full_cycle).toBeTruthy();
  expect(result.values.full_cycle).toHaveLength(1);
  expect(result.values.full_cycle_numbers).toEqual(['EP1234567A1']);
  expect(result.values.base_docdb.fullnumber).toBe('EP1234567A1');
  expect(result.values.base_epodoc.fullnumber).toBe('EP1234567');
  expect(result.values.base_citations).toEqual(['US7654321B2']);
  expect(result.values.base_flat).toMatchObject({ format: 'docdb', country: 'EP', docnumber: '42' });
  expect(result.values.query_link).toContain('pn%3D');
  expect(result.values.query_link).toContain('EP%201');
  expect(result.values.query_links[0]).toContain('query-link');
  expect(result.values.metadata.parameters).toEqual({ modifiers: ['full-cycle'] });
  expect(result.values.metadata.dirty_true).toBeTruthy();
  expect(result.values.metadata.dirty_false).toBeFalsy();
  expect(result.values.metadata.url).toContain('pagesize=50');
  expect(result.values.metadata.url_print).toContain('mode=print');
  expect(result.values.metadata.url_pdf).toContain('pdf=true');
  expect(result.values.metadata_apply.modifiers['recent-pub']).toBeTruthy();
  expect(result.values.metadata_reset).toBeNull();
  expect(result.values.metadata_defaults).toBe(25);
  expect(result.values.collection.numbers).toEqual(['EP1234567A1']);
  expect(result.values.collection.placeholders).toEqual(['EP1234567A1']);
  expect(result.values.family.url).toContain('constituents=biblio');
  expect(result.values.family.parsed).toHaveLength(1);
  expect(result.values.search).toEqual(['EP1234567A1']);
  expect(result.values.fulltext.datasource).toBe('EPO/OPS');
  expect(result.values.fulltext.claims.EN.text).toContain('A claim');
  expect(result.values.fulltext.description.DE.text).toContain('Ein Absatz');
  expect(result.values.fulltext.collected.EN.text).toContain('Collected');
});

test('exercises OPS search success and error handling', async ({ page }) => {
  await open_modules(page);
  const result = await page.evaluate(() => {
    const require = window.__webpackRequire;
    const {
      OpsExchangeMetadata,
      OpsPublishedDataSearch,
    } = require('../../../patzilla-ui/access/epo-ops.js');

    const payload = {
      'ops:world-patent-data': {
        'ops:biblio-search': {
          '@total-result-count': '2',
          'ops:query': { $: 'pn=EP1' },
          'ops:range': { '@begin': '1', '@end': '10' },
          'ops:search-result': {
            'exchange-documents': [
              {
                'exchange-document': [
                  {
                    '@country': 'EP',
                    '@doc-number': '1',
                    '@kind': 'A1',
                    'bibliographic-data': {
                      'publication-reference': {
                        'document-id': [
                          {
                            '@document-id-type': 'docdb',
                            country: { $: 'EP' },
                            'doc-number': { $: '1' },
                            kind: { $: 'A1' },
                            date: { $: '20200101' },
                          },
                        ],
                      },
                    },
                  },
                ],
              },
              {
                'exchange-document': [
                  {
                    '@status': 'invalid result',
                    '@country': 'US',
                    '@doc-number': '2',
                    '@kind': 'A1',
                    'bibliographic-data': {
                      'publication-reference': {
                        'document-id': [
                          {
                            '@document-id-type': 'docdb',
                            country: { $: 'US' },
                            'doc-number': { $: '2' },
                            kind: { $: 'A1' },
                            date: { $: '20200202' },
                          },
                        ],
                      },
                    },
                  },
                ],
              },
            ],
          },
        },
      },
    };

    const search = new OpsPublishedDataSearch();
    const documents = new Backbone.Collection();
    const empty_documents = new Backbone.Collection();
    const missing_documents = new Backbone.Collection();
    const invalid_documents = new Backbone.Collection();
    const metadata = new OpsExchangeMetadata();
    metadata.set('query_data', {
      modifiers: { 'full-cycle': true, 'recent-pub': true, 'first-pub': true },
    });

    search.fetch = function (options) {
      options.success(search, payload, {
        xhr: { getResponseHeader: () => '["keyword"]' },
      });
      return 'success';
    };
    const success = search.perform(
      documents,
      metadata,
      { expression: 'pn=EP1', filter: '' },
      '1-10'
    );

    const empty_search = new OpsPublishedDataSearch();
    empty_search.fetch = function (options) {
      options.success(empty_search, {}, { xhr: { getResponseHeader: () => null } });
      return 'empty';
    };
    empty_search.perform(
      empty_documents,
      metadata,
      { expression: 'pn=EP1', filter: '' },
      '1-10'
    );

    const missing = new OpsPublishedDataSearch();
    missing.fetch = function (options) {
      options.error(missing, { status: 404 });
      return 'missing';
    };
    missing.perform(
      missing_documents,
      metadata,
      { expression: 'pn=EP1', filter: '' },
      '1-10'
    );

    const invalid = new OpsPublishedDataSearch();
    invalid.fetch = function (options) {
      options.error(invalid, {
        status: 500,
        statusText: 'Internal Server Error',
        responseText: '',
        responseJSON: null,
        getResponseHeader: () => null,
      });
      return 'invalid';
    };
    invalid.perform(
      invalid_documents,
      metadata,
      { expression: 'pn=EP1', filter: '' },
      '1-10'
    );

    return {
      success,
      count: documents.length,
      empty_count: empty_documents.length,
      missing_count: missing_documents.length,
      invalid_count: invalid_documents.length,
      result_count: metadata.get('result_count'),
      range: metadata.get('result_range'),
      keywords: metadata.get('keywords'),
    };
  });

  expect(result.success).toBe('success');
  expect(result.count).toBe(1);
  expect(result.empty_count).toBe(0);
  expect(result.missing_count).toBe(0);
  expect(result.invalid_count).toBe(0);
  expect(result.result_count).toBe('2');
  expect(result.range).toBe('1-10');
  expect(result.keywords).toContain('keyword');
});
