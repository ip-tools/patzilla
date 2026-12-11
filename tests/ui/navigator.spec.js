const { test, expect } = require('@playwright/test');

test('navigator loads the query builder', async ({ page }) => {
  const response = await page.goto('/navigator/');

  expect(response?.ok()).toBe(true);
  await expect(page.locator('#querybuilder-area')).toBeAttached();
});

test('uses the previous info palette and environment badge', async ({ page }) => {
  const response = await page.goto('/navigator/');

  expect(response?.ok()).toBe(true);
  const badge = page.locator('.environment-badge .badge');
  await expect(badge).toHaveClass(/text-bg-info/);
  await expect(badge).toHaveCSS('background-color', 'rgb(23, 162, 184)');
  await expect(page.locator('.btn-info').first())
    .toHaveCSS('background-color', 'rgb(23, 162, 184)');
});

test('keeps header branding within the viewport', async ({ page }) => {
  const response = await page.goto('/navigator/');

  expect(response?.ok()).toBe(true);
  const layout = await page.evaluate(() => ({
    viewport: window.innerWidth,
    scrollWidth: document.body.scrollWidth,
    logoRight: document.querySelector('.header-content-right')
      .getBoundingClientRect().right,
  }));
  expect(layout.scrollWidth).toBeLessThanOrEqual(layout.viewport);
  expect(layout.logoRight).toBeLessThanOrEqual(layout.viewport);
});

test('does not decorate carousel or pagination controls as links', async ({
  page,
}) => {
  await page.goto('/navigator/');

  const decorations = await page.evaluate(() => {
    const container = document.createElement('div');
    container.innerHTML = [
      '<a href="#" class="carousel-control-prev">previous</a>',
      '<a href="#" class="carousel-control-rotate">rotate</a>',
      '<div class="pagination"><a href="#">page</a></div>',
    ].join('');
    document.body.append(container);

    const result = {};
    for (const [name, selector] of Object.entries({
      carousel: '.carousel-control-prev',
      rotate: '.carousel-control-rotate',
      pagination: '.pagination a',
    })) {
      const element = container.querySelector(selector);
      element.focus();
      result[name] = getComputedStyle(element).textDecorationLine;
    }
    container.remove();
    return result;
  });

  expect(decorations).toEqual({
    carousel: 'none',
    rotate: 'none',
    pagination: 'none',
  });
});

test('anchors the bibliographic source label to the details bottom', async ({
  page,
}) => {
  await page.goto('/navigator/');

  const offset = await page.evaluate(() => {
    const host = document.createElement('div');
    host.className = 'row';
    host.innerHTML = [
      '<div class="col-lg-5" style="min-height: 600px"></div>',
      '<div class="col-lg-7 tab-content document-details',
      '            d-flex flex-column justify-content-between">',
      '  <div class="tab-pane active">',
      '    <dl class="dl-horizontal-biblio"><dt>(71)</dt><dd>ACME</dd></dl>',
      '    <div class="text-align-right text-small text-muted mt-auto">',
      '      Bibliographic data source: OPS',
      '    </div>',
      '  </div>',
      '</div>',
    ].join('');
    document.body.append(host);

    const details = host.querySelector('.document-details')
      .getBoundingClientRect();
    const label = host.querySelector('.text-muted').getBoundingClientRect();
    const result = details.bottom - label.bottom;
    host.remove();
    return result;
  });

  expect(offset).toBeCloseTo(0, 1);
});

test('keeps family view buttons compact', async ({ page }) => {
  await page.goto('/navigator/');

  const layout = await page.evaluate(() => {
    const host = document.createElement('div');
    host.className = 'row';
    host.innerHTML = [
      '<div class="col-lg-5" style="min-height: 400px"></div>',
      '<div class="col-lg-7 tab-content document-details',
      '            d-flex flex-column justify-content-between">',
      '  <div class="tab-pane active">',
      '    <strong>Patent family</strong>',
      '    <div class="nav d-inline-flex flex-nowrap btn-group tabs family-chooser">',
      '      <button class="btn btn-secondary btn-sm active">Compact</button>',
      '      <button class="btn btn-secondary btn-sm">Full</button>',
      '      <button class="btn btn-secondary btn-sm">Citations</button>',
      '    </div>',
      '  </div>',
      '</div>',
    ].join('');
    document.body.append(host);

    const pane = host.querySelector('.tab-pane').getBoundingClientRect();
    const chooser = host.querySelector('.family-chooser').getBoundingClientRect();
    const result = { paneWidth: pane.width, chooserWidth: chooser.width };
    host.remove();
    return result;
  });

  expect(layout.chooserWidth).toBeLessThan(layout.paneWidth / 2);
});

test('patent view boots the embedded navigator', async ({ page }) => {
  const errors = [];
  page.on('pageerror', (error) => errors.push(error.message));

  const response = await page.goto('/navigator/view/pn/EP0666667A2');

  expect(response?.ok()).toBe(true);
  await page.waitForFunction(() => Boolean(window.navigatorApp?.embeddingController));
  expect(errors).toEqual([]);
});
