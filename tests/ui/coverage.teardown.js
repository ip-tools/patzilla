// -*- coding: utf-8 -*-
// (c) 2014-2026 Andreas Motl <andreas.motl@ip-tools.org>
// Merge worker coverage and generate the LCOV report for Codecov.
const { CoverageReport } = require('monocart-coverage-reports');
const coverageOptions = require('./coverage.config');

module.exports = async function globalTeardown() {
  if (process.env.COVERAGE !== '1') {
    return;
  }

  const report = new CoverageReport(coverageOptions);
  const results = await report.generate();
  if (!results || results.files.length === 0) {
    throw new Error('No JavaScript coverage was collected.');
  }
  console.log(
    `JavaScript coverage: ${results.files.length} files, ` +
      `${results.summary.lines.covered}/${results.summary.lines.total} lines`
  );
};
