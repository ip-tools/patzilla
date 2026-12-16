// (c) 2014-2026 Andreas Motl <andreas.motl@ip-tools.org>
// Shared helpers for exercising bundled UI modules from Playwright.

// Load the navigator and expose webpack's module loader to the page.
async function open_modules(page) {
  const response = await page.goto('/navigator/');
  if (!response || !response.ok()) {
    throw new Error('Unable to load the navigator');
  }
  await page.waitForFunction(() => Boolean(window.navigatorApp?.basketModel));
  await page.evaluate(() => {
    if (window.__webpackRequire) {
      return;
    }
    self.webpackChunk.push([
      ['coverage-modules'],
      {},
      function (require) {
        window.__webpackRequire = require;
      },
    ]);
  });
}

// Resolve a first-party module through the navigator bundle.
function module_path(name) {
  return `../../../patzilla-ui/${name}`;
}

module.exports = { module_path, open_modules };
