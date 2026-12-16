// (c) 2014-2026 Andreas Motl <andreas.motl@ip-tools.org>
// Exercise IFI CLAIMS data source adapters.
const { test, expect } = require('../../coverage.fixture');
const { open_modules } = require('../support');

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
