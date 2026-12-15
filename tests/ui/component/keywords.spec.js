const { test, expect } = require('../coverage.fixture');

test.use({ storageState: { cookies: [], origins: [] } });

// Open the navigator and activate the keywords workspace tab.
async function openKeywordEditor(page) {
  const response = await page.goto('/navigator/');
  expect(response?.ok()).toBe(true);
  await expect(page.locator('#querybuilder-area')).toBeVisible();
  await page.waitForFunction(() => Boolean(window.navigatorApp?.keywords));

  // The editor is available to subscribers only; enable it for the test.
  await page.evaluate(() => {
    window.navigatorApp.keywords.module_available = true;
  });
  await page.locator('#project-workspace-tab-keywords').click();

  const editor = page.locator('#keyword-editor');
  await expect(editor).toBeVisible();
  await expect(editor).toHaveAttribute('data-ready', 'true');
  return editor;
}

test.describe('keyword editor', () => {
  test('opens in the keywords tab', async ({ page }) => {
    const editor = await openKeywordEditor(page);

    await expect(page.locator('#project-workspace-tab-keywords')).toHaveClass(/active/);
    await expect(page.locator('#project-workspace-pane-keywords')).toBeVisible();
    await expect(editor.locator('#keyword-editor-label')).toHaveText('Keyword editor');
    await expect(editor.locator('.keyword-editor-row')).toHaveCount(7);
    await expect(editor.locator('.keyword-editor-row').first()).toContainText('yellow');
    await expect(editor.locator('#keywords-yellow')).toBeEnabled();

    await page.locator('#project-workspace-tab-search').click();
    await expect(editor).toBeHidden();
  });

  test('saves keyword maps', async ({ page }) => {
    const editor = await openKeywordEditor(page);

    const row = editor.locator('.keyword-editor-row[data-name="yellow"]');
    const input = row.locator('#keywords-yellow');
    await input.fill('laser');
    await input.press('Enter');
    await input.fill('optic');
    await input.press('Enter');
    await expect(row.locator('.keyword-editor-chip-text')).toHaveText(['laser', 'optic']);
    await expect(row.locator('.keyword-editor-count')).toHaveText('2 keywords');
    await expect(editor.locator('#keyword-editor-status')).toHaveText('Unsaved changes');
    await expect(editor.locator('#keyword-editor-save-button')).toHaveClass(/btn-primary/);

    await editor.locator('#keyword-editor-save-button').click();

    await expect(page.locator('md-gb-snackbar [part="label"]'))
      .toHaveText('Keywords saved.');
    await expect(editor.locator('#keyword-editor-status')).toHaveText('');
    await expect(editor.locator('#keyword-editor-save-button')).toHaveClass(/btn-outline-primary/);

    // Read back from localforage, not just the in-memory model.
    await expect.poll(async () => page.evaluate(async () => {
      const app = window.navigatorApp;
      const model = app.keywords.keywordmaps.findWhere({name: 'yellow'});
      const dump = await app.storage.dump();
      return dump.database[`KeywordMap/${model.id}`]?.keywords;
    })).toEqual(['laser', 'optic']);
  });

  test('edits keyword chips with multi-word values and removal', async ({ page }) => {
    const editor = await openKeywordEditor(page);

    const row = editor.locator('.keyword-editor-row[data-name="yellow"]');
    const input = row.locator('#keywords-yellow');
    await expect(input).toBeEnabled();

    // Spaces stay inside a keyword; Enter commits the chip.
    await input.fill('machine learning');
    await input.press('Enter');
    await expect(row.locator('.keyword-editor-chip-text'))
      .toHaveText(['machine learning']);

    // A comma commits the current draft, too.
    await input.fill('neural network');
    await input.press(',');
    await expect(row.locator('.keyword-editor-chip-text'))
      .toHaveText(['machine learning', 'neural network']);

    // Remove the trailing chip through its button.
    await row.locator('.keyword-editor-chip-remove').last().click();
    await expect(row.locator('.keyword-editor-chip-text'))
      .toHaveText(['machine learning']);

    // Backspace on the empty entry field removes the remaining chip.
    await expect(input).toBeFocused();
    await input.press('Backspace');
    await expect(row.locator('.keyword-editor-chip')).toHaveCount(0);
    await expect(row.locator('.keyword-editor-count')).toHaveText('No keywords');
  });

  test('turns pasted keyword lists into chips', async ({ page }) => {
    const editor = await openKeywordEditor(page);

    const row = editor.locator('.keyword-editor-row[data-name="yellow"]');
    const input = row.locator('#keywords-yellow');
    await expect(input).toBeEnabled();

    // Dispatch a paste event with a mixed comma- and newline-separated list.
    await input.evaluate((element, text) => {
      const clipboardData = new DataTransfer();
      clipboardData.setData('text/plain', text);
      element.dispatchEvent(new ClipboardEvent('paste', {
        bubbles: true,
        cancelable: true,
        clipboardData,
      }));
    }, 'laser\noptic, sensor');

    await expect(row.locator('.keyword-editor-chip-text'))
      .toHaveText(['laser', 'optic', 'sensor']);
    await expect(row.locator('.keyword-editor-count')).toHaveText('3 keywords');
  });

  test('copies row keywords as a newline-separated list', async ({ page }) => {
    await page.context().grantPermissions(['clipboard-read', 'clipboard-write']);
    const editor = await openKeywordEditor(page);

    const row = editor.locator('.keyword-editor-row[data-name="yellow"]');
    const input = row.locator('#keywords-yellow');
    await expect(input).toBeEnabled();

    await input.fill('laser');
    await input.press('Enter');
    await input.fill('machine learning');
    await input.press('Enter');

    await row.locator('.keyword-editor-copy').click();
    await expect.poll(() => page.evaluate(() => navigator.clipboard.readText()))
      .toBe('laser\nmachine learning');
  });

  test('enables keyword rows added after the editor is ready', async ({ page }) => {
    const editor = await openKeywordEditor(page);

    await page.evaluate(() => {
      window.navigatorApp.keywords.keywordmaps.add({
        name: 'red',
        keywords: [],
        style: {backgroundColor: 'red'},
      });
    });

    await expect(editor.locator('#keywords-red')).toBeEnabled();
  });
});
