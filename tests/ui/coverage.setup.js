// -*- coding: utf-8 -*-
// (c) 2014-2026 Andreas Motl <andreas.motl@ip-tools.org>
// Remove stale coverage data before Playwright starts its workers.
const fs = require('fs');
const coverageOptions = require('./coverage.config');

module.exports = async function globalSetup() {
  if (process.env.COVERAGE !== '1') {
    return;
  }
  fs.rmSync(coverageOptions.outputDir, { recursive: true, force: true });
};
