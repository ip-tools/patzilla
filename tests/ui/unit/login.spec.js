// (c) 2014-2026 Andreas Motl <andreas.motl@ip-tools.org>
// Exercise login page helpers and error feedback.
const { test, expect } = require('../coverage.fixture');

test('adjusts login helper links and shows an error rumble', async ({ page }) => {
  await page.goto('/navigator/login?error=true&reason=denied');
  await expect(page.locator('.login-box')).toBeVisible();
  const links = await page.evaluate(() => {
    $('#mail-register').triggerHandler('click');
    $('#mail-login-failed').triggerHandler('click');
    $('#visit-demo').triggerHandler('click');
    return {
      register: $('#mail-register').attr('href'),
      support: $('#mail-login-failed').attr('href'),
      demo: $('#visit-demo').attr('href'),
    };
  });

  expect(links.register).toContain('mailto:');
  expect(decodeURIComponent(links.register)).toContain('subject=');
  expect(links.support).toContain('mailto:');
  expect(decodeURIComponent(links.support)).toContain('Login keeps failing');
  expect(links.demo).toContain('/navigator/');
});

test('reports rejected and failed magic link requests', async ({ page }) => {
  await page.route(
    (url) => url.pathname === '/api/identity/magic-link',
    (route) => route.fulfill({
      status: 400,
      contentType: 'application/json',
      body: JSON.stringify({
        errors: [{ description: 'Please provide a valid email address.' }],
      }),
    })
  );

  await page.goto('/navigator/login');
  await page.fill('#magic-link-email', 'invalid@example.org');
  await page.click('#magic-link-submit');
  await expect(page.locator('#magic-link-feedback')).toHaveClass(/alert-danger/);
  await expect(page.locator('#magic-link-feedback')).toContainText(
    'Please provide a valid email address.'
  );

  await page.unroute((url) => url.pathname === '/api/identity/magic-link');
  await page.route(
    (url) => url.pathname === '/api/identity/magic-link',
    (route) => route.abort()
  );
  await page.fill('#magic-link-email', 'network@example.org');
  await page.click('#magic-link-submit');
  await expect(page.locator('#magic-link-feedback')).toHaveClass(/alert-danger/);
  await expect(page.locator('#magic-link-feedback')).toContainText('Network error');
});
