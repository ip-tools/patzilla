const { test, expect } = require('@playwright/test');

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
