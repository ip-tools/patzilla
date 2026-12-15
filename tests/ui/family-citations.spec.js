// (c) 2014-2026 Andreas Motl <andreas.motl@ip-tools.org>
const { test, expect } = require('./coverage.fixture');

test.use({ storageState: { cookies: [], origins: [] } });

async function loadNavigator(page) {
  const response = await page.goto('/navigator/');
  expect(response?.ok()).toBe(true);
  await expect(page.locator('#querybuilder-area')).toBeAttached();
  await page.waitForFunction(() => Boolean(window.navigatorApp?.document_details));
}

async function renderCitationEnvironment(page, config) {
  return page.evaluate((config) => {
    const model = {
      has_citations: () => true,
      get_patent_citation_list: (links, id_type, options) => {
        if (options?.members_no_us) {
          return [];
        }
        return config.citations;
      },
      get_same_citations_query: () => config.same_citations_query || '',
      get_citing_query: () => {
        if (config.citing_query === null) {
          throw new Error('not implemented');
        }
        return config.citing_query;
      },
      get_publication_number: () => config.publication_number || 'EP666666',
    };

    const html = window.navigatorApp.document_details.get_citations_environment_button(
      model,
      config.options
    );
    const container = document.createElement('div');
    container.innerHTML = html;

    return {
      html,
      links: Array.from(container.querySelectorAll('a')).map((link) => ({
        href: link.getAttribute('href'),
        text: link.textContent.trim().replace(/\s+/g, ' '),
      })),
    };
  }, config);
}

function familyMember(country, doc_number, citations = []) {
  const document_id = (type) => ({
    '@document-id-type': type,
    ...(type === 'docdb' && { country: { $: country }, kind: { $: 'A' } }),
    'doc-number': { $: doc_number },
    date: { $: '19920101' },
  });

  const publication_reference = {
    'document-id': [document_id('docdb'), document_id('epodoc')],
  };

  return {
    '@family-id': doc_number,
    'publication-reference': publication_reference,
    'exchange-document': {
      '@country': country,
      '@doc-number': doc_number,
      '@kind': 'A',
      'bibliographic-data': {
        'publication-reference': publication_reference,
        ...(citations.length > 0 && {
          'references-cited': {
            citation: citations.map((citation, index) => ({
              '@cited-phase': 'APP',
              '@cited-by': 'EXA',
              '@sequence': String(index + 1),
              patcit: {
                '@dnum-type': 'publication number',
                '@num': String(index + 1),
                'document-id': [
                  {
                    '@document-id-type': 'epodoc',
                    'doc-number': { $: citation },
                  },
                ],
              },
            })),
          },
        }),
      },
    },
  };
}

async function showFamilyCitations(page, members) {
  await page.route(
    (url) =>
      url.pathname.startsWith('/api/ops/publication/') &&
      url.pathname.endsWith('/family/inpadoc'),
    async (route) => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          'ops:world-patent-data': {
            'ops:patent-family': {
              'ops:family-member': members,
            },
          },
        }),
      });
    }
  );

  await page.evaluate(() => {
    const container = document.createElement('div');
    container.className = 'ops-collection-entry';
    container.innerHTML = `
      <div class="document-details">
        <div class="document-details-content keyword"></div>
      </div>`;
    document.body.append(container);

    window.navigatorApp.document_details.display_family(
      {
        get_publication_number: () => 'US1234567',
        get: () => 'ops',
      },
      window.$(container),
      'citations'
    );
  });

  const table = page.locator('#ops-family-citations-collection');
  await expect(table).toBeVisible();
  return table;
}

test('hides empty citation environment links without patent citations', async ({ page }) => {
  await loadNavigator(page);

  const result = await renderCitationEnvironment(page, {
    citations: [],
    citing_query: null,
  });

  expect(result.links).toEqual([]);
  expect(result.html.trim()).toBe('');
});

test('hides empty citation environment links without non-US citations', async ({ page }) => {
  await loadNavigator(page);

  const result = await renderCitationEnvironment(page, {
    citations: ['US1234567'],
    citing_query: null,
    options: { members_no_us: true },
  });

  expect(result.links).toEqual([]);
  expect(result.html.trim()).toBe('');
});

test('renders citation environment links with populated values', async ({ page }) => {
  await loadNavigator(page);

  const result = await renderCitationEnvironment(page, {
    citations: ['US1234567', 'EP7654321'],
    same_citations_query: 'ct=US1234567 OR ct=EP7654321',
    citing_query: null,
  });

  expect(result.links).toEqual([
    {
      href: '?numberlist=US1234567%2CEP7654321',
      text: 'Documents cited: pn in (56)',
    },
    {
      href: '?query=ct%3DUS1234567%20OR%20ct%3DEP7654321',
      text: 'Documents citing same citations: ct in (56)',
    },
  ]);
});

test('keeps the citing link when no references are cited', async ({ page }) => {
  await loadNavigator(page);

  const result = await renderCitationEnvironment(page, {
    citations: [],
    citing_query: 'ct=EP666666',
    publication_number: 'EP666666',
  });

  expect(result.links).toEqual([
    {
      href: '?query=ct%3DEP666666',
      text: 'Documents citing EP666666',
    },
  ]);
});

test('hides family citation summary rows without patent citations', async ({ page }) => {
  await loadNavigator(page);

  const table = await showFamilyCitations(page, [familyMember('US', '1234567')]);

  await expect(table.locator('tbody tr')).toHaveCount(1);
  await expect(table).not.toContainText('Citation references from all family members');
  await expect(table).not.toContainText('Citation references from non-US family members');
});

test('hides the non-US summary row without non-US citations', async ({ page }) => {
  await loadNavigator(page);

  const table = await showFamilyCitations(page, [
    familyMember('US', '1234567', ['US7654321']),
    familyMember('EP', '7654321'),
  ]);

  await expect(table.locator('tbody tr')).toHaveCount(3);
  await expect(table).toContainText('Citation references from all family members (#1)');
  await expect(table).not.toContainText('Citation references from non-US family members');
});

test('shows family citation summary rows with citations', async ({ page }) => {
  await loadNavigator(page);

  const table = await showFamilyCitations(page, [
    familyMember('US', '1234567', ['US7654321']),
    familyMember('EP', '7654321', ['EP1234567']),
  ]);

  await expect(table.locator('tbody tr')).toHaveCount(4);
  await expect(table).toContainText('Citation references from all family members (#2)');
  await expect(table).toContainText('Citation references from non-US family members');
});
