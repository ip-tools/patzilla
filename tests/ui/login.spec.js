// (c) 2014-2026 Andreas Motl <andreas.motl@ip-tools.org>
const { test, expect } = require('./coverage.fixture');

test('magic link requests stay on the login page', async ({ page }) => {
  await page.goto('/navigator/login');

  // `a@b` passes the browser's email validation, but is rejected by the
  // application, so this exercises the feedback path without sending mail.
  await page.fill('#magic-link-email', 'a@b');
  await page.click('#magic-link-submit');

  await expect(page).toHaveURL(/\/navigator\/login$/);
  await expect(page.locator('#magic-link-feedback')).toBeVisible();
  await expect(page.locator('#magic-link-feedback')).toContainText('valid email address');
});

test('login and magic-link pages display a modal backdrop', async ({ page }) => {
  await page.goto('/navigator/login');
  await expect(page.locator('.login-modal')).toBeVisible();
  await expect(page.locator('.modal-backdrop')).toHaveCount(1);

  await page.goto('/navigator/auth/magic/verify?token=invalid');
  await expect(page.locator('.login-modal')).toBeVisible();
  await expect(page.locator('.modal-backdrop')).toHaveCount(1);
});
