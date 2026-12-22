// (c) 2014-2026 Andreas Motl <andreas.motl@ip-tools.org>
// Exercise the print-mode readiness marker used by the PDF renderer.
const { test, expect } = require('../coverage.fixture');
const { open_modules } = require('./support');

test.use({ storageState: { cookies: [], origins: [] } });

test('signals ready after asynchronous search results render', async ({ page }) => {
  await open_modules(page);

  const before = await page.evaluate(() => {
    const require = window.__webpackRequire;
    const { setup_pdf_readiness } = require(
      '../../../patzilla-ui/navigator/app/pdf-readiness.js'
    );

    const config = { mode: 'print', query: 'pn=EP1' };
    const listeners = {};
    const app = {
      options: { config: { get: (key) => config[key] } },
      on: (event, handler) => {
        listeners[event] = handler;
      },
    };

    setup_pdf_readiness(app);
    const search = {};
    const states = [document.documentElement.dataset.pdfState];
    listeners['search:before'](search);
    states.push(document.documentElement.dataset.pdfState);

    window.__pdfReadiness = { listeners, search };
    return states;
  });

  await page.evaluate(() =>
    window.__pdfReadiness.listeners['results:ready'](window.__pdfReadiness.search)
  );
  await page.waitForFunction(
    () => document.documentElement.dataset.pdfState === 'ready'
  );

  const ready = await page.evaluate(
    () => document.documentElement.dataset.pdfState
  );
  expect(before).toEqual(['loading', 'loading']);
  expect(ready).toEqual('ready');
});

test('reports failed searches as error and recovers on retry', async ({ page }) => {
  await open_modules(page);

  const states = await page.evaluate(() => {
    const require = window.__webpackRequire;
    const { setup_pdf_readiness } = require(
      '../../../patzilla-ui/navigator/app/pdf-readiness.js'
    );

    const config = { mode: 'print', query: 'pn=EP1' };
    const listeners = {};
    const app = {
      options: { config: { get: (key) => config[key] } },
      on: (event, handler) => {
        listeners[event] = handler;
      },
    };

    setup_pdf_readiness(app);
    const search = {};
    listeners['search:before'](search);
    listeners['search:failure'](search, { status: 503 });
    const states = [document.documentElement.dataset.pdfState];

    window.__pdfReadiness = { listeners, search };
    return states;
  });

  await page.evaluate(async () => {
    window.__pdfReadiness.listeners['results:ready'](window.__pdfReadiness.search);
    await new Promise((resolve) => {
      window.requestAnimationFrame(() => window.requestAnimationFrame(resolve));
    });
  });

  const failed = await page.evaluate(
    () => document.documentElement.dataset.pdfState
  );
  expect(states).toEqual(['error']);
  expect(failed).toEqual('error');

  await page.evaluate(() => {
    window.__pdfReadiness.search = {};
    window.__pdfReadiness.listeners['search:before'](window.__pdfReadiness.search);
  });
  const loading = await page.evaluate(
    () => document.documentElement.dataset.pdfState
  );
  expect(loading).toEqual('loading');

  await page.evaluate(() =>
    window.__pdfReadiness.listeners['results:ready'](window.__pdfReadiness.search)
  );
  await page.waitForFunction(
    () => document.documentElement.dataset.pdfState === 'ready'
  );
  const ready = await page.evaluate(
    () => document.documentElement.dataset.pdfState
  );
  expect(ready).toEqual('ready');
});

test('treats 404 search responses as valid empty results', async ({ page }) => {
  await open_modules(page);

  await page.evaluate(() => {
    const require = window.__webpackRequire;
    const { setup_pdf_readiness } = require(
      '../../../patzilla-ui/navigator/app/pdf-readiness.js'
    );

    const config = { mode: 'print', query: 'pn=EP1' };
    const listeners = {};
    const app = {
      options: { config: { get: (key) => config[key] } },
      on: (event, handler) => {
        listeners[event] = handler;
      },
    };

    setup_pdf_readiness(app);
    const search = {};
    listeners['search:before'](search);
    listeners['search:failure'](search, { status: 404 });
    listeners['results:ready'](search);
  });

  await page.waitForFunction(
    () => document.documentElement.dataset.pdfState === 'ready'
  );
  const ready = await page.evaluate(
    () => document.documentElement.dataset.pdfState
  );
  expect(ready).toEqual('ready');
});

test('ignores failures from searches superseded by a newer search', async ({ page }) => {
  await open_modules(page);

  await page.evaluate(() => {
    const require = window.__webpackRequire;
    const { setup_pdf_readiness } = require(
      '../../../patzilla-ui/navigator/app/pdf-readiness.js'
    );
    const config = { mode: 'print', query: 'pn=EP1' };
    const listeners = {};
    const app = {
      options: { config: { get: (key) => config[key] } },
      on: (event, handler) => {
        listeners[event] = handler;
      },
    };

    setup_pdf_readiness(app);
    const first = {};
    const second = {};
    listeners['search:before'](first);
    listeners['search:before'](second);
    listeners['search:failure'](first, { status: 503 });

    window.__pdfReadiness = { listeners, second };
  });

  const loading = await page.evaluate(
    () => document.documentElement.dataset.pdfState
  );
  expect(loading).toEqual('loading');

  await page.evaluate(() =>
    window.__pdfReadiness.listeners['results:ready'](window.__pdfReadiness.second)
  );
  await page.waitForFunction(
    () => document.documentElement.dataset.pdfState === 'ready'
  );
});

test('ignores completion from a superseded search', async ({ page }) => {
  await open_modules(page);

  await page.evaluate(async () => {
    const require = window.__webpackRequire;
    const { setup_pdf_readiness } = require(
      '../../../patzilla-ui/navigator/app/pdf-readiness.js'
    );
    const config = { mode: 'print', query: 'pn=EP1' };
    const listeners = {};
    const app = {
      options: { config: { get: (key) => config[key] } },
      on: (event, handler) => {
        listeners[event] = handler;
      },
    };

    setup_pdf_readiness(app);
    const first = {};
    const second = {};
    listeners['search:before'](first);
    listeners['search:before'](second);
    listeners['results:ready'](first);
    await new Promise((resolve) => {
      window.requestAnimationFrame(() => window.requestAnimationFrame(resolve));
    });

    window.__pdfReadiness = { listeners, second };
  });

  const loading = await page.evaluate(
    () => document.documentElement.dataset.pdfState
  );
  expect(loading).toEqual('loading');

  await page.evaluate(() =>
    window.__pdfReadiness.listeners['results:ready'](window.__pdfReadiness.second)
  );
  await page.waitForFunction(
    () => document.documentElement.dataset.pdfState === 'ready'
  );
});
