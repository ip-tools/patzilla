// -*- coding: utf-8 -*-
// Remove stale coverage data before Playwright starts its workers.
const fs = require('fs');
const coverageOptions = require('./coverage.config');

module.exports = async function globalSetup() {
  if (process.env.COVERAGE !== '1') {
    return;
  }
  fs.rmSync(coverageOptions.outputDir, { recursive: true, force: true });
};
