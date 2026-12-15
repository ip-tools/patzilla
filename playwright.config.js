// (c) 2014-2026 Andreas Motl <andreas.motl@ip-tools.org>
const { defineConfig, devices } = require('@playwright/test');

const baseURL = 'http://127.0.0.1:5543';

module.exports = defineConfig({
  testDir: './tests/ui',

  // Browser coverage adds measurable overhead to the UI tests.
  timeout: process.env.COVERAGE === '1' ? 60_000 : 30_000,

  globalSetup: require.resolve('./tests/ui/coverage.setup'),
  globalTeardown: require.resolve('./tests/ui/coverage.teardown'),

  use: {
    baseURL,
    trace: 'retain-on-failure',
  },

  projects: [
    { name: 'chromium', use: { ...devices['Desktop Chrome'] } },
  ],

  webServer: {
    command: '.venv/bin/patzilla serve tests/ui/ci.ini',
    url: `${baseURL}/navigator/`,
    timeout: 60_000,
    reuseExistingServer: true,
    stdout: 'pipe',
    stderr: 'pipe',
  },
});
