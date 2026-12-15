// (c) 2014-2026 Andreas Motl <andreas.motl@ip-tools.org>
const { test, expect } = require('../coverage.fixture');

test('renders friendly prose for an expired permalink', async ({ page, request }) => {
  // Sign a permalink that has already expired.
  const response = await request.post('/api/opaquelinks/token?ttl=-1', {
    data: { project: 'query-permalink', query: 'txt=telecommunication' },
  });
  expect(response.ok()).toBe(true);
  const token = await response.json();

  const navigation = await page.goto(`/navigator/?op=${encodeURIComponent(token)}`);
  expect(navigation?.ok()).toBe(true);

  const alert = page.locator('#alert-area');
  await expect(alert).toContainText(/validity time of this link has expired at \d{4}-\d{2}-\d{2}/);
  // The raw backend message must not leak into the user-facing alert.
  await expect(alert).not.toContainText('Opaque parameter token expired');
  // The test configuration does not provide a purchase address, so the
  // contact sentence must be omitted instead of rendering an empty link.
  await expect(alert).not.toContainText('Please contact us at');
});
