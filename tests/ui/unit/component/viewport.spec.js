// (c) 2014-2026 Andreas Motl <andreas.motl@ip-tools.org>
// Exercise viewport navigation helpers.
const { test, expect } = require('../../coverage.fixture');
const { open_modules } = require('../support');

test.use({ storageState: { cookies: [], origins: [] } });

test('navigates viewport items and collection actions', async ({ page }) => {
  await open_modules(page);
  const result = await page.evaluate(() => {
    const viewport = navigatorApp.viewport;
    const calls = { basket: [], pages: [] };
    const original_basket = navigatorApp.basketModel;
    const original_remove = navigatorApp.remove_from_basket;
    const original_rate = navigatorApp.document_rate;
    const original_set_page = navigatorApp.paginationViewBottom.set_page;

    navigatorApp.basketModel = {
      add: (number) => calls.basket.push({ action: 'add', number }),
    };
    navigatorApp.remove_from_basket = (number) => calls.basket.push({ action: 'remove', number });
    navigatorApp.document_rate = (number, score, dismiss) => {
      calls.basket.push({ action: 'rate', number, score, dismiss });
      return $.Deferred().resolve().promise();
    };
    navigatorApp.paginationViewBottom.set_page = (page) => calls.pages.push(page);

    const entry = $(
      '<div class="ops-collection-entry" data-document-number="EP1">' +
        '<a class="document-anchor" style="position:fixed;top:0;left:0">anchor</a>' +
        '<span id="rate-patent-number-EP1"></span>' +
      '</div>'
    ).appendTo('body');
    entry[0].scrollIntoView();

    const document = viewport.get_document();
    const number = viewport.get_document_number_in_focus();
    const rating = viewport.get_rating_widget('EP1');
    viewport.document_add_basket();
    viewport.document_remove_basket();
    viewport.document_rate(2);
    viewport.activate_rating_widget();

    // Empty document list and the removed-family empty page.
    $('.ops-collection-entry').remove();
    viewport.document_add_basket();
    viewport.document_remove_basket();
    viewport.document_rate(1);
    $('body').append(
      '<div id="family-members-removed-empty-page"></div>' +
      '<button id="next-page-with-results-button" data-next-page="4"></button>'
    );
    viewport.next_item({ paging: true });
    viewport.previous_item({ paging: true });

    // Regular next/previous targets and pagination overlays.
    const first = $(
      '<div class="ops-collection-entry"><a class="document-anchor" ' +
      'style="position:fixed;top:20px;left:0">first</a></div>'
    ).appendTo('body');
    const second = $(
      '<div class="ops-collection-entry"><a class="document-anchor" ' +
      'style="position:fixed;top:40px;left:0">second</a></div>'
    ).appendTo('body');
    first[0].scrollIntoView();
    viewport.next_item({ paging: true });
    viewport.previous_item({ paging: true });

    $('.ops-collection-entry, #family-members-removed-empty-page, ' +
      '#next-page-with-results-button').remove();
    navigatorApp.basketModel = original_basket;
    navigatorApp.remove_from_basket = original_remove;
    navigatorApp.document_rate = original_rate;
    navigatorApp.paginationViewBottom.set_page = original_set_page;

    return {
      calls,
      document: document.length,
      number,
      rating: rating.length,
    };
  });

  expect(result.document).toBe(1);
  expect(result.number).toBe('EP1');
  expect(result.rating).toBe(1);
  expect(result.calls.basket).toEqual(
    expect.arrayContaining([
      { action: 'add', number: 'EP1' },
      { action: 'remove', number: 'EP1' },
      expect.objectContaining({ action: 'rate', number: 'EP1', score: 2 }),
    ])
  );
  expect(result.calls.pages).toContain(4);
});
