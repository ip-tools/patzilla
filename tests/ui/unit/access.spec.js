// (c) 2014-2026 Andreas Motl <andreas.motl@ip-tools.org>
// Exercise data source adapters through the bundled UI modules.
const { test, expect } = require('../coverage.fixture');
const { module_path, open_modules } = require('./support');

test.use({ storageState: { cookies: [], origins: [] } });

function ificlaims_payload() {
  const ifi_id = (format, country, docnumber, kind, date) => ({
    '@format': format,
    ...(country && { country: { $t: country } }),
    'doc-number': { $t: docnumber },
    ...(kind && { kind: { $t: kind } }),
    date: { $t: date },
  });

  return {
    '@country': 'EP',
    '@doc-number': '1234567',
    '@kind': 'A1',
    'bibliographic-data': {
      'publication-reference': {
        'document-id': [
          ifi_id('docdb', 'EP', '1234567', 'A1', '20200102'),
          ifi_id('epo', null, 'EP1234567', 'A1', '20200102'),
          ifi_id('original', null, '1234567', 'A1', '20200102'),
        ],
      },
      'application-reference': {
        'document-id': [
          ifi_id('docdb', 'EP', '19000001', 'A', '20190101'),
          ifi_id('epo', null, 'EP19123456', 'A', '20190101'),
          ifi_id('original', null, '19000001', 'A', '20190101'),
        ],
      },
      'priority-claims': {
        'priority-claim': [
          {
            'document-id': [
              ifi_id('epo', null, 'US123456', 'A', '20180101'),
              ifi_id('original', null, 'US123456', 'A', '20180101'),
            ],
          },
          {
            'document-id': [
              ifi_id('epo', null, 'DE765432', 'A', '20180202'),
            ],
          },
        ],
      },
      'technical-data': {
        'invention-title': [
          { '@lang': 'en', $t: 'A test title' },
          { '@lang': 'de', $t: 'Ein Testtitel' },
        ],
        'classifications-ipc': {
          'classification-ipc': [
            { $t: 'A01B 1/00' },
            { $t: 'C07D 401/00' },
          ],
        },
        'classifications-ipcr': {
          'classification-ipcr': [
            { $t: 'A01B 1/00 20060101' },
          ],
        },
        'classifications-cpc': {
          'classification-cpc': [
            { $t: 'Y02E 10/00' },
          ],
        },
        citations: {
          'patent-citations': {
            patcit: [
              {
                'document-id': [
                  ifi_id('docdb', 'US', '7654321', 'B2', '20100101'),
                  ifi_id('epo', null, 'US7654321', 'B2', '20100101'),
                ],
              },
              {
                'document-id': [
                  ifi_id('epodoc', null, 'US1234567A', null, '20090101'),
                ],
              },
            ],
          },
        },
      },
      parties: {
        applicants: {
          applicant: [
            {
              '@format': 'epo',
              '@sequence': '1',
              addressbook: {
                'last-name': { $t: ' ACME GmbH ' },
                address: { country: { $t: 'EP' } },
              },
            },
            {
              '@format': 'original',
              '@sequence': '1',
              addressbook: { 'last-name': { $t: 'ACME ORIGINAL' } },
            },
            {
              '@format': 'epo',
              '@sequence': '2',
              addressbook: { name: { $t: ' Beta AG ' } },
            },
          ],
        },
        inventors: {
          inventor: [
            {
              '@format': 'epo',
              '@sequence': '1',
              addressbook: { 'last-name': { $t: 'Doe, John' } },
            },
            {
              '@format': 'original',
              '@sequence': '1',
              addressbook: { 'last-name': { $t: 'Doe, John' } },
            },
          ],
        },
      },
    },
    abstract: [
      { '@lang': 'en', p: [{ $t: 'An abstract.' }] },
      { p: [{ $t: 'An abstract without language.' }] },
    ],
    claims: [
      {
        '@lang': 'EN',
        claim: [
          { '@num': '0001', 'claim-text': { $t: '1. A device.' } },
          { '@num': '2', 'claim-text': [{ $t: '2. A subclaim.' }, { $t: 'More text.' }] },
          { '@num': '3', 'claim-text': { u: { $t: '3. A dependent claim.' } } },
          { 'claim-text': { $t: '< Claim 1 > A rewritten claim.' } },
        ],
      },
      {
        '@lang': 'DE',
        claim: [{ $t: '1. Eine Vorrichtung.' }],
      },
    ],
    description: [
      {
        '@lang': 'EN',
        p: [
          { '@num': '0001', $t: '0001 A first paragraph.' },
          { u: [{ $t: 'A list entry.' }, { $t: 'Another list entry.' }] },
          { img: { '@id': 'FIG-1' } },
          { chemistry: { img: { '@id': 'CHEM-1' } } },
          { $t: '< 0001 > A numbered paragraph.' },
          { $t: 'Line one\nLine two' },
        ],
      },
      {
        '@lang': 'DE',
        'technical-field': { p: { $t: 'The technical field of the invention' } },
        'background-art': { p: [{ $t: 'Background technology' }, { $t: 'More background' }] },
        'summary-of-invention': {
          'tech-problem': { p: { $t: 'The problem to solve' } },
        },
        'description-of-embodiments': { p: [{ figref: { $t: 'Embodiment' } }] },
      },
    ],
    'full-cycle': [{}],
  };
}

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

test('parses IFI CLAIMS documents and query links', async ({ page }) => {
  await open_modules(page);
  const result = await page.evaluate((payload) => {
    const require = window.__webpackRequire;
    const { IFIClaimsDocument } = require('../../../patzilla-ui/access/ificlaims.js');
    const document = new IFIClaimsDocument(payload);
    Object.assign(document, payload);
    const failures = {};
    const call = (name, action) => {
      try {
        return action();
      } catch (error) {
        failures[name] = String(error);
      }
    };

    const values = {
      datasource: call('datasource', () => document.get_datasource_label()),
      patent_number: call('patent_number', () => document.get_patent_number()),
      document_number: call('document_number', () => document.get_document_number()),
      unique_key: call('unique_key', () => document.get_unique_key()),
      publication_docdb: call('publication_docdb', () => document.get_publication_number('docdb')),
      publication_epo: call('publication_epo', () => document.get_publication_number('epodoc')),
      application_docdb: call('application_docdb', () => document.get_application_number('docdb')),
      publication_date: call('publication_date', () => document.get_publication_date()),
      application_date: call('application_date', () => document.get_application_date()),
      application_references: call('application_references', () => document.get_application_references()),
      priorities: call('priorities', () => document.get_priority_claims()),
      schemes: call('schemes', () => document.get_classification_schemes()),
      classifications: call('classifications', () => document.get_classifications()),
      classifications_linked: call('classifications_linked', () => document.get_classifications(true)),
      abstracts: call('abstracts', () => document.get_abstract_list()),
      applicants: call('applicants', () => document.get_applicants()),
      applicants_linked: call('applicants_linked', () => document.get_applicants(true)),
      inventors: call('inventors', () => document.get_inventors()),
      titles: call('titles', () => document.get_title_list()),
      has_fulltext: call('has_fulltext', () => document.has_fulltext()),
      has_citations: call('has_citations', () => document.has_citations()),
      citations: call('citations', () => document.get_patent_citation_list(false, 'docdb')),
      citations_linked: call('citations_linked', () => document.get_patent_citation_list(true, 'epodoc')),
      npl: call('npl', () => document.get_npl_citation_list()),
      citing: call('citing', () => document.get_citing_query()),
      same: call('same', () => document.get_same_citations_query()),
      all: call('all', () => document.get_all_citations_query()),
      items: call('items', () => document.get_items_query(['EP1', 'EP2'], 'pn', 'OR')),
      flat: call('flat', () => document.flatten_document_id({
        '@document-id-type': 'docdb',
        'doc-number': '42',
        kind: { $t: 'A' },
      })),
      has_full_cycle: call('has_full_cycle', () => document.has_full_cycle()),
      full_cycle_numbers: call('full_cycle_numbers', () => document.get_full_cycle_numbers()),
    };

    return { failures, values };
  }, ificlaims_payload());

  expect(result.failures).toEqual({});
  expect(result.values.datasource).toBe('IFI CLAIMS');
  expect(result.values.patent_number).toBe('EP1234567A1');
  expect(result.values.publication_epo).toBe('EP1234567A1');
  expect(result.values.application_docdb).toBe('EP19000001A');
  expect(result.values.publication_date).toBe('2020-01-02');
  expect(result.values.application_date).toBe('2019-01-01');
  expect(result.values.application_references).toContain('original: 19000001');
  expect(result.values.priorities).toHaveLength(2);
  expect(result.values.schemes).toContain('CPC');
  expect(result.values.classifications.IPC).toHaveLength(2);
  expect(result.values.classifications_linked.IPC[0]).toContain('query-link');
  expect(result.values.abstracts).toHaveLength(2);
  expect(result.values.applicants).toHaveLength(2);
  expect(result.values.applicants_linked[0].display).toContain('query-link');
  expect(result.values.inventors).toHaveLength(1);
  expect(result.values.titles).toEqual(['[EN] A test title', '[DE] Ein Testtitel']);
  expect(result.values.has_fulltext).toBeTruthy();
  expect(result.values.has_citations).toBeTruthy();
  expect(result.values.citations).toEqual(['US7654321B2', 'US1234567A']);
  expect(result.values.citations_linked[0]).toContain('query-link');
  expect(result.values.npl).toEqual([]);
  expect(result.values.citing).toBe('ct=EP1234567A1');
  expect(result.values.same).toBe('ct=US7654321B2 OR ct=US1234567A');
  expect(result.values.all).toBe('pn=US7654321B2 OR pn=US1234567A');
  expect(result.values.items).toBe('pn=EP1 OR pn=EP2');
  expect(result.values.flat).toMatchObject({ format: 'docdb', docnumber: '42', kind: 'A' });
  expect(result.values.has_full_cycle).toBeTruthy();
  expect(result.values.full_cycle_numbers).toEqual([]);
});

test('parses IFI CLAIMS claims and descriptions from the download endpoint', async ({ page }) => {
  const payload = ificlaims_payload();
  await page.route(
    (url) => url.pathname === '/api/ificlaims/download/EP1234567A1.json',
    (route) => route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({ 'patent-document': payload }),
    })
  );

  await open_modules(page);
  const result = await page.evaluate(async () => {
    const require = window.__webpackRequire;
    const { IFIClaimsFulltext } = require('../../../patzilla-ui/access/ificlaims.js');
    const fulltext = new IFIClaimsFulltext('EP1234567A1');
    const failures = {};
    const run = async (name, action) => {
      try {
        return await action();
      } catch (error) {
        failures[name] = error;
      }
    };

    const claims = await run('claims', () => fulltext.get_claims());
    const description = await run('description', () => fulltext.get_description());
    const parsed = run('parsed', () => ({
      claim_list: fulltext.parse_claim_list([
        { $t: '1. First claim' },
        { 'claim-text': [{ $t: '2. Second claim' }] },
      ]),
      claim_text: fulltext.parse_claim_text({
        '@num': '0007',
        'claim-text': { $t: '7. A numbered claim' },
      }),
      claim_rewrite: fulltext.parse_claim_text({
        'claim-text': { $t: '< Claim 1 > Rewritten< Claim 2 > Twice' },
      }),
      description_list: fulltext.parse_description_list([
        { $t: '【 The technical field of 】' },
        { $t: 'Technical field' },
      ], { original_label: 'The technical field of', label: 'Technical field' }),
      description_img: fulltext.parse_description_text({ img: { '@id': 'FIG-9' } }),
      description_chemistry: fulltext.parse_description_text({
        chemistry: { img: { '@id': 'CHEM-9' } },
      }),
      description_u: fulltext.parse_description_text({
        u: [{ $t: 'first' }, { $t: 'second' }],
      }),
      description_num: fulltext.parse_description_text(
        { '@num': '0042', $t: '0042 Numbered text' }
      ),
      description_markup: fulltext.parse_description_text({
        $t: '< 0001 > A paragraph\nwith line break',
      }),
      by_en: fulltext.fulltext_by_language({ EN: { text: 'EN' }, DE: { text: 'DE' } }),
      by_de: fulltext.fulltext_by_language({ DE: { text: 'DE' } }),
      by_other: fulltext.fulltext_by_language({ FR: { text: 'FR' } }),
      by_empty: fulltext.fulltext_by_language({}),
      collected: fulltext.collect_fulltext_items(
        [{ '@lang': 'EN', claim: [{ $t: 'Claim' }] }],
        (item) => fulltext.parse_claim_list(item.claim)
      ),
      datasource: fulltext.get_datasource_label(),
    }));

    return {
      claims,
      description,
      parsed: await parsed,
      failures,
    };
  });

  expect(result.failures).toEqual({});
  expect(result.claims.EN.text).toContain('1. A device.');
  expect(result.claims.EN.text).toContain('<br/>');
  expect(result.claims.DE.text).toContain('Eine Vorrichtung');
  expect(result.description.EN.text).toContain('A first paragraph');
  expect(result.description.DE.text).toContain('Technical field');
  expect(result.parsed.claim_list[1]).toContain('2. Second claim');
  expect(result.parsed.claim_text).toBe('7. A numbered claim');
  expect(result.parsed.claim_rewrite).toContain('<br/><br/>');
  expect(result.parsed.description_img).toContain('FIG-9');
  expect(result.parsed.description_chemistry).toContain('CHEM-9');
  expect(result.parsed.description_u).toBe('Empty');
  expect(result.parsed.description_num).toContain('[0042]');
  expect(result.parsed.by_en.text).toBe('DE');
  expect(result.parsed.by_de.text).toBe('DE');
  expect(result.parsed.by_other.text).toBe('FR');
  expect(result.parsed.by_empty).toEqual([]);
  expect(result.parsed.collected.EN.text).toBe('Claim');
  expect(result.parsed.datasource).toBe('IFI CLAIMS');
});

test('reports IFI CLAIMS fulltext failures', async ({ page }) => {
  await page.route(
    (url) => url.pathname.startsWith('/api/ificlaims/download/'),
    (route) => route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({ 'patent-document': {} }),
    })
  );

  await open_modules(page);
  const result = await page.evaluate(async () => {
    const require = window.__webpackRequire;
    const { IFIClaimsFulltext } = require('../../../patzilla-ui/access/ificlaims.js');
    const fulltext = new IFIClaimsFulltext('EP0000000A1');
    const claims = await fulltext.get_claims().then(
      () => null,
      (error) => error
    );
    const description = await fulltext.get_description().then(
      () => null,
      (error) => error
    );
    return { claims, description };
  });

  expect(result.claims.html).toContain('No claims available');
  expect(result.description.html).toContain('No description available');
});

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

test('queries Espacenet and DEPATISconnect fulltext endpoints', async ({ page }) => {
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
    const { DepatisConnectFulltext } = require('../../../patzilla-ui/access/depatisnet.js');

    const espacenet = new EspacenetFulltext('EP1234567A1');
    const depatisnet = new DepatisConnectFulltext('DE1234567A1');

    return {
      espacenet: {
        datasource: espacenet.get_datasource_label(),
        claims: await espacenet.get_claims(),
        description: await espacenet.get_description(),
        abstract: await espacenet.get_abstract('de'),
      },
      depatisnet: {
        datasource: depatisnet.get_datasource_label(),
        claims: await depatisnet.get_claims(),
        description: await depatisnet.get_description(),
        abstract: await depatisnet.get_abstract('de'),
      },
    };
  });

  expect(result.espacenet.datasource).toBe('EPO/Espacenet');
  expect(result.espacenet.claims.lang).toBe('EN');
  expect(result.espacenet.claims.html).toContain('/claims');
  expect(result.espacenet.description.html).toContain('/description');
  expect(result.espacenet.abstract.lang).toBe('DE');
  expect(result.depatisnet.datasource).toBe('DPMA/DEPATISnet');
  expect(result.depatisnet.claims.lang).toBe('DE');
  expect(result.depatisnet.description.html).toContain('/description');
  expect(result.depatisnet.abstract.html).toContain('/abstract');
});

test('reports Espacenet and DEPATISconnect fulltext failures', async ({ page }) => {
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
    const { DepatisConnectFulltext } = require('../../../patzilla-ui/access/depatisnet.js');
    const espacenet = new EspacenetFulltext('EP0000000A1');
    const depatisnet = new DepatisConnectFulltext('DE0000000A1');

    return {
      espacenet_claims: await espacenet.get_claims(),
      espacenet_description: await espacenet.get_description(),
      espacenet_abstract: await espacenet.get_abstract().then(
        () => null,
        (error) => error
      ),
      depatisnet_claims: await depatisnet.get_claims(),
      depatisnet_description: await depatisnet.get_description(),
      depatisnet_abstract: await depatisnet.get_abstract().then(
        () => null,
        (error) => error
      ),
    };
  });

  expect(result.espacenet_claims.html).toBe('No data available');
  expect(result.espacenet_description.html).toBe('No data available');
  expect(result.espacenet_abstract.html).toBe('No data available');
  expect(result.depatisnet_claims.html).toBe('No data available');
  expect(result.depatisnet_description.html).toBe('No data available');
  expect(result.depatisnet_abstract.html).toBe('No data available');
});

test('exercises generic data source search and crawler helpers', async ({ page }) => {
  await open_modules(page);
  const result = await page.evaluate(() => {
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
    const crawler_url = crawler.start();
    const crawler_numbers = crawler.decode_numberlist({ numbers: ['EP1A1', 'EP1B1'] });
    const filtered = crawler.apply_filter(['EP1A1', 'EP1B1', 'EP1A1']);

    const failing_crawler = new DatasourceCrawler({
      datasource: 'ops',
      constituents: 'other',
      query: { expression: 'pn=EP1', filter: '' },
    });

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
      crawler_url: crawler_url && 'deferred',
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
  expect(result.crawler_url).toBe('deferred');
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
