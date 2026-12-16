// (c) 2014-2026 Andreas Motl <andreas.motl@ip-tools.org>
// Exercise document comments.
const { test, expect } = require('../../coverage.fixture');
const { open_modules } = require('../support');

test.use({ storageState: { cookies: [], origins: [] } });

const OPS_DOCUMENT_PAYLOAD = {
  'ops:world-patent-data': {
    'ops:biblio-search': {
      '@total-result-count': '1',
      'ops:query': { $: 'pn=EP0666667', '@syntax': 'CQL' },
      'ops:range': { '@begin': '1', '@end': '10' },
      'ops:search-result': {
        'exchange-documents': {
          'exchange-document': [
            {
              '@system': 'ops.epo.org',
              '@family-id': '10750037',
              '@country': 'EP',
              '@doc-number': '0666667',
              '@kind': 'A2',
              'bibliographic-data': {
                'publication-reference': {
                  'document-id': [
                    {
                      '@document-id-type': 'docdb',
                      country: { $: 'EP' },
                      'doc-number': { $: '0666667' },
                      kind: { $: 'A2' },
                      date: { $: '19950809' },
                    },
                    {
                      '@document-id-type': 'epodoc',
                      'doc-number': { $: 'EP0666667' },
                      date: { $: '19950809' },
                    },
                  ],
                },
                'application-reference': {
                  '@doc-id': '17109249',
                  'document-id': [
                    {
                      '@document-id-type': 'docdb',
                      country: { $: 'EP' },
                      'doc-number': { $: '95300331' },
                      kind: { $: 'A' },
                      date: { $: '19950119' },
                    },
                    {
                      '@document-id-type': 'epodoc',
                      'doc-number': { $: 'EP19950300331' },
                      date: { $: '19950119' },
                    },
                  ],
                },
                'invention-title': [
                  { $: 'Performance and status monitoring.', '@lang': 'en' },
                ],
              },
              abstract: { '@lang': 'en', p: { $: 'Abstract text.' } },
            },
          ],
        },
      },
    },
  },
};

test('renders documents, comments, and comment hotkeys', async ({ page }) => {
  await page.route(
    (url) => url.pathname === '/api/ops/published-data/search',
    (route) => route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify(OPS_DOCUMENT_PAYLOAD),
    })
  );

  await page.goto('/navigator/view/pn/EP0666667A2');
  await expect(page.locator('.ops-collection-entry')).toHaveCount(1);
  await expect(page.locator('.comment-button')).toHaveCount(1);

  await page.evaluate(() => {
    const manager = $('.comment-button').data('comment_manager');
    $('.comment-button').trigger('click');
    manager.toggle_edit();
    manager.comment_text.get_widget().show();
  });
  const textarea = page.locator('.area-comment-text textarea');
  await expect(textarea).toBeVisible();
  await textarea.fill('A comment for this document.');
  await textarea.blur();
  await expect
    .poll(async () => (
      await page.locator('.comment-button').evaluate((element) =>
        $(element).data('comment_manager').model.get('text')
      )
    ))
    .toBe('A comment for this document.');

  const comment = await page.evaluate(async () => {
    const manager = $('.comment-button').data('comment_manager');
    const saved = manager.model.get('text');
    manager.comment_text.clear();
    manager.toggle_edit();
    manager.comment_text.focus_textarea();
    navigatorApp.comments.toggle_by_element($('.ops-collection-entry'));
    navigatorApp.comments.toggle_all();
    $(document).trigger($.Event('keydown', { which: 67, keyCode: 67, shiftKey: true }));
    return {
      saved,
      comments: navigatorApp.comments.store.length,
    };
  });

  expect(comment.saved).toBe('A comment for this document.');
  expect(comment.comments).toBeGreaterThanOrEqual(1);
});
