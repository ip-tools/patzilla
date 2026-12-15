// -*- coding: utf-8 -*-
// (c) 2014-2026 Andreas Motl <andreas.motl@ip-tools.org>
// Playwright fixture that records native Chromium coverage for each test.
const base = require('@playwright/test');
const { CoverageReport } = require('monocart-coverage-reports');
const coverageOptions = require('./coverage.config');

const enabled = process.env.COVERAGE === '1';
const report = enabled ? new CoverageReport(coverageOptions) : null;

const test = base.test.extend({
  coverage: [
    async ({ page, browserName }, use) => {
      // Coverage is only available in Chromium and only requested on demand.
      if (!enabled || browserName !== 'chromium') {
        await use();
        return;
      }

      await page.coverage.startJSCoverage({ resetOnNavigation: false });
      try {
        await use();
      } finally {
        if (!page.isClosed()) {
          try {
            const entries = await page.coverage.stopJSCoverage();
            if (Array.isArray(entries) && entries.length > 0) {
              await report.add(entries);
            }
          } catch (error) {
            // Keep the original test failure if coverage collection itself fails.
            // The global teardown reports a missing report.
            console.warn(`Unable to collect UI coverage: ${error.message}`);
          }
        }
      }
    },
    { auto: true },
  ],
});

module.exports = {
  test,
  expect: base.expect,
};
