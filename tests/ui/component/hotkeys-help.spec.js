// (c) 2014-2026 Andreas Motl <andreas.motl@ip-tools.org>
const { test, expect } = require('../coverage.fixture');

test('renders textual keyboard shortcuts on the hotkeys help page', async ({ page }) => {
  const errors = [];
  page.on('pageerror', (error) => errors.push(error.message));

  const response = await page.goto('/navigator/help/hotkeys');
  expect(response && response.ok()).toBeTruthy();

  await expect(page.locator('#hotkeys-help')).toBeVisible();

  // "CTRL+RETURN" is plain text in the template.
  const returnRow = page.locator('#hotkeys-help tr').filter({ hasText: 'CTRL+RETURN' });
  await expect(returnRow.locator('kbd.kbKey.kbCTRL')).toHaveText('CTRL');
  await expect(returnRow.locator('kbd.kbKey.kbRETURN')).toHaveText('RETURN');
  await expect(returnRow.locator('kbd.kbCTRL + b.kbConcat + kbd.kbRETURN'))
    .toHaveCount(1);

  // "SHIFT + P" exercises a single-letter key.
  const letterRow = page.locator('#hotkeys-help tr').filter({ hasText: /SHIFT\s*\+\s*P\b/ });
  await expect(letterRow.locator('kbd.kbKey.kbP')).toHaveText('P');

  // Existing <kbd> markup must not be rendered a second time.
  await expect(page.locator('#hotkeys-help kbd kbd')).toHaveCount(0);

  expect(errors).toEqual([]);
});
