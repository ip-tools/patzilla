// (c) 2014-2026 Andreas Motl <andreas.motl@ip-tools.org>
const { test, expect } = require('./coverage.fixture');

test.use({ storageState: { cookies: [], origins: [] } });

test('loads and decodes drawings before sliding, and wraps around at the ends', async ({ page }) => {
  const response = await page.goto('/navigator/');
  expect(response && response.ok()).toBeTruthy();
  await page.waitForFunction(() => Boolean(window.navigatorApp?.document_carousel));

  await page.route('**/api/drawing/**', async (route) => {
    const url = new URL(route.request().url());
    const pageNumber = Number(url.searchParams.get('page') || 1);
    await new Promise((resolve) => setTimeout(resolve, 50));
    await route.fulfill({
      status: 200,
      contentType: 'image/svg+xml',
      body: `<svg xmlns="http://www.w3.org/2000/svg" width="200" height="200" viewBox="0 0 200 200">
        <rect width="200" height="200" fill="#f0f0f0"/>
        <text x="100" y="110" text-anchor="middle" font-size="48">${pageNumber}</text>
      </svg>`,
    });
  });

  await page.evaluate(() => {
    const entry = document.createElement('div');
    entry.className = 'ops-collection-entry';
    entry.dataset.documentNumber = 'TESTDOC';
    entry.innerHTML = `
      <div id="drawings-carousel-test" class="carousel slide drawings-carousel" data-totalcount="3">
        <div class="carousel-inner">
          <div class="carousel-item active">
            <img src="/api/drawing/TESTDOC" class="d-block w-100" alt="" />
          </div>
        </div>
        <div>
          <a class="carousel-control-prev" href="#drawings-carousel-test" role="button" data-bs-slide="prev"></a>
          <a class="carousel-control-next" href="#drawings-carousel-test" role="button"></a>
          <div class="drawing-info">
            Drawing #<span class="drawing-number">1</span><span class="drawing-totalcount"></span>
          </div>
        </div>
      </div>`;
    document.body.append(entry);

    window.__drawingCarouselEvents = [];
    const carousel = entry.querySelector('.drawings-carousel');
    const items = () => [...carousel.querySelectorAll('.carousel-inner > .carousel-item')];
    const activeIndex = () => items().findIndex((item) => item.classList.contains('active'));

    carousel.addEventListener('slide.bs.carousel', () => {
      const incoming = items()[activeIndex() + 1] || items()[0];
      const image = incoming && incoming.querySelector('img');
      window.__drawingCarouselEvents.push({
        type: 'slide',
        src: image && image.getAttribute('src'),
        decoded: Boolean(image && image.dataset.decoded),
      });
    });
    carousel.addEventListener('slid.bs.carousel', () => {
      window.__drawingCarouselEvents.push({
        type: 'slid',
        index: activeIndex() + 1,
        count: items().length,
      });
    });

    // Make decoding observable so the test can verify that the image is
    // decoded before Bootstrap starts the transition.
    const decode = HTMLImageElement.prototype.decode;
    HTMLImageElement.prototype.decode = function() {
      if (!(this.getAttribute('src') || '').startsWith('/api/drawing/')) {
        return decode.call(this);
      }
      return new Promise((resolve, reject) => {
        setTimeout(() => {
          this.dataset.decoded = 'true';
          decode.call(this).then(resolve, reject);
        }, 100);
      });
    };

    window.navigatorApp.document_carousel.setup_ui();
  });

  const next = page.locator('#drawings-carousel-test .carousel-control-next');

  await next.click();
  await page.waitForFunction(
    () => window.__drawingCarouselEvents.filter((event) => event.type === 'slid').length === 1
  );

  expect(await page.evaluate(() => window.__drawingCarouselEvents[0])).toMatchObject({
    type: 'slide',
    src: '/api/drawing/TESTDOC?page=2',
    decoded: true,
  });
  expect(await page.evaluate(() => window.__drawingCarouselEvents[1])).toMatchObject({
    type: 'slid',
    index: 2,
  });

  // Advancing past the last drawing wraps around to the first one.
  await next.click();
  await page.waitForFunction(
    () => window.__drawingCarouselEvents.filter((event) => event.type === 'slid').length === 2
  );
  await next.click();
  await page.waitForFunction(
    () => window.__drawingCarouselEvents.filter((event) => event.type === 'slid').length === 3
  );

  let state = await page.evaluate(() => {
    const carousel = document.querySelector('#drawings-carousel-test');
    const items = [...carousel.querySelectorAll('.carousel-inner > .carousel-item')];
    return {
      active: items.findIndex((item) => item.classList.contains('active')) + 1,
      count: items.length,
    };
  });
  expect(state).toEqual({ active: 1, count: 3 });

  // Navigating to the previous drawing from the first one wraps around
  // to the last drawing.
  await page.locator('#drawings-carousel-test .carousel-control-prev').click();
  await page.waitForFunction(
    () => window.__drawingCarouselEvents.filter((event) => event.type === 'slid').length === 4
  );

  state = await page.evaluate(() => {
    const carousel = document.querySelector('#drawings-carousel-test');
    const items = [...carousel.querySelectorAll('.carousel-inner > .carousel-item')];
    return {
      active: items.findIndex((item) => item.classList.contains('active')) + 1,
      count: items.length,
    };
  });
  expect(state).toEqual({ active: 3, count: 3 });
});
