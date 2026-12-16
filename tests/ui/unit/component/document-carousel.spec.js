// (c) 2014-2026 Andreas Motl <andreas.motl@ip-tools.org>
// Exercise document carousel helpers.
const { test, expect } = require('../../coverage.fixture');
const { open_modules } = require('../support');

test.use({ storageState: { cookies: [], origins: [] } });

test('updates carousel metadata and loading state', async ({ page }) => {
  await open_modules(page);
  const result = await page.evaluate(() => {
    const carousel = navigatorApp.document_carousel;
    const container = $(
      '<div class="ops-collection-entry">' +
        '<div class="drawing-number"></div>' +
        '<div class="drawing-totalcount"></div>' +
        '<div class="drawings-carousel">' +
          '<div class="carousel-inner">' +
            '<div class="carousel-item active"><img></div>' +
            '<div class="carousel-item"><img></div>' +
          '</div>' +
          '<button class="carousel-control-prev"></button>' +
          '<button class="carousel-control-next"></button>' +
        '</div>' +
      '</div>'
    ).appendTo('body');
    const widget = container.find('.drawings-carousel');

    const index = carousel.carousel_item_index(widget);
    widget.data('totalcount', 1);
    carousel.update_carousel_metadata(widget);
    const one = {
      number: container.find('.drawing-number').text(),
      total: container.find('.drawing-totalcount').text(),
      prev: container.find('.carousel-control-prev').css('display'),
    };
    widget.data('totalcount', 5);
    carousel.update_carousel_metadata(widget);
    const many = {
      total: container.find('.drawing-totalcount').text(),
      prev: container.find('.carousel-control-prev').css('display'),
    };
    widget.removeData('totalcount');
    carousel.update_carousel_metadata(widget);
    const unknown = container.find('.carousel-control-next').css('display');

    const first_load = carousel.carousel_load_drawing(widget, 1);
    const second_load = carousel.carousel_load_drawing(widget, 1);
    widget.data('totalcount', 1);
    const done_load = carousel.carousel_load_drawing(widget, 1);

    container.remove();
    return { index, one, many, unknown, first_load, second_load, done_load };
  });

  expect(result.index).toBe(1);
  expect(result.one.number).toBe('1');
  expect(result.one.total).toBe('/1');
  expect(result.one.prev).toBe('none');
  expect(result.many.total).toBe('/5');
  expect(result.many.prev).not.toBe('none');
  expect(result.unknown).toBe('none');
  expect(result.first_load).toBeDefined();
  expect(result.second_load).toBeDefined();
  expect(result.done_load).toBeDefined();
});
