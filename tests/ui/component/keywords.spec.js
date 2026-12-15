// (c) 2014-2026 Andreas Motl <andreas.motl@ip-tools.org>
const { test, expect } = require('../coverage.fixture');

test.use({ storageState: { cookies: [], origins: [] } });

// Open the navigator with an empty storage state.
async function openNavigator(page) {
  const response = await page.goto('/navigator/');
  expect(response?.ok()).toBe(true);
  await expect(page.locator('#querybuilder-area')).toBeVisible();
  await page.waitForFunction(() => Boolean(window.navigatorApp?.keywords));
}

// Open the navigator and activate the keywords workspace tab.
async function openKeywordEditor(page) {
  await openNavigator(page);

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

    // Saving must not rebuild or duplicate the editor rows.
    await expect(editor.locator('.keyword-editor-row')).toHaveCount(7);
    await expect(editor.locator('#keywords-yellow')).toHaveCount(1);

    // Read back from localforage, not just the in-memory model.
    await expect.poll(async () => page.evaluate(async () => {
      const app = window.navigatorApp;
      const model = app.keywords.keywordmaps.findWhere({name: 'yellow'});
      const dump = await app.storage.dump();
      return dump.database[`KeywordMap/${model.id}`]?.keywords;
    })).toEqual(['laser', 'optic']);
  });

  test('keeps edits made during saving marked as unsaved', async ({ page }) => {
    const editor = await openKeywordEditor(page);
    const row = editor.locator('.keyword-editor-row[data-name="yellow"]');
    const input = row.locator('#keywords-yellow');

    await input.fill('laser');
    await input.press('Enter');

    // Gate the persistence callback so an edit can race with this save.
    await page.evaluate(() => {
      const app = window.navigatorApp;
      const model = app.keywords.keywordmaps.findWhere({name: 'yellow'});
      const originalSave = model.save;
      window.__keywordSaveGate = new Promise((resolve) => {
        window.__releaseKeywordSave = resolve;
      });
      model.save = function(attributes, options) {
        window.__keywordSaveStarted = true;
        return originalSave.call(this, attributes, {
          ...options,
          success: (...args) => window.__keywordSaveGate.then(() => options.success(...args)),
          error: (...args) => window.__keywordSaveGate.then(() => options.error(...args)),
        });
      };
    });

    await editor.locator('#keyword-editor-save-button').click();
    await page.waitForFunction(() => window.__keywordSaveStarted === true);

    // Add another keyword while persistence is still pending.
    await input.fill('optic');
    await input.press('Enter');
    await expect(row.locator('.keyword-editor-chip-text')).toHaveText(['laser', 'optic']);

    await page.evaluate(() => window.__releaseKeywordSave());
    await expect(page.locator('md-gb-snackbar [part="label"]'))
      .toHaveText('Keywords saved.');

    // The newer edit is not part of the saved snapshot, so it stays dirty.
    await expect(editor.locator('#keyword-editor-status')).toHaveText('Unsaved changes');
    await expect(editor.locator('#keyword-editor-save-button')).toHaveClass(/btn-primary/);
    await expect.poll(async () => page.evaluate(async () => {
      const app = window.navigatorApp;
      const model = app.keywords.keywordmaps.findWhere({name: 'yellow'});
      const dump = await app.storage.dump();
      return dump.database[`KeywordMap/${model.id}`]?.keywords;
    })).toEqual(['laser']);

    // A second save includes the newer edit and clears the status.
    await editor.locator('#keyword-editor-save-button').click();
    await expect(editor.locator('#keyword-editor-status')).toHaveText('');
    await expect.poll(async () => page.evaluate(async () => {
      const app = window.navigatorApp;
      const model = app.keywords.keywordmaps.findWhere({name: 'yellow'});
      const dump = await app.storage.dump();
      return dump.database[`KeywordMap/${model.id}`]?.keywords;
    })).toEqual(['laser', 'optic']);
  });

  test('reports keyword save failures', async ({ page }) => {
    const editor = await openKeywordEditor(page);
    const row = editor.locator('.keyword-editor-row[data-name="yellow"]');
    const input = row.locator('#keywords-yellow');

    await input.fill('laser');
    await input.press('Enter');

    // Simulate a storage error for this keyword map.
    await page.evaluate(() => {
      const model = window.navigatorApp.keywords.keywordmaps.findWhere({name: 'yellow'});
      model.save = function(attributes, options) {
        options.error();
        return false;
      };
    });

    await editor.locator('#keyword-editor-save-button').click();
    await expect(page.locator('md-gb-snackbar [part="label"]'))
      .toHaveText('Could not save keywords.');
    await expect(editor.locator('#keyword-editor-status')).toHaveText('Unsaved changes');
    await expect(editor.locator('#keyword-editor-save-button')).toHaveClass(/btn-primary/);
  });

  test('detects keywords that were not persisted', async ({ page }) => {
    const editor = await openKeywordEditor(page);
    const row = editor.locator('.keyword-editor-row[data-name="yellow"]');
    const input = row.locator('#keywords-yellow');

    await input.fill('laser');
    await input.press('Enter');

    // Report success without persisting the updated keyword list.
    await page.evaluate(() => {
      const model = window.navigatorApp.keywords.keywordmaps.findWhere({name: 'yellow'});
      model.save = function(attributes, options) {
        this.set('keywords', []);
        options.success();
        return false;
      };
    });

    await editor.locator('#keyword-editor-save-button').click();
    await expect(page.locator('md-gb-snackbar [part="label"]'))
      .toHaveText('Could not save keywords.');
    await expect(editor.locator('#keyword-editor-status')).toHaveText('Unsaved changes');
  });

  test('reports collection fetch failures', async ({ page }) => {
    const editor = await openKeywordEditor(page);

    // Simulate an unavailable keyword map collection during save.
    await page.evaluate(() => {
      const collection = window.navigatorApp.keywords.keywordmaps;
      collection.fetch = function(options) {
        options.error();
        return false;
      };
    });

    await editor.locator('#keyword-editor-save-button').click();
    await expect(page.locator('md-gb-snackbar [part="label"]'))
      .toHaveText('Could not save keywords.');
  });

  test('reports persistence verification failures', async ({ page }) => {
    const editor = await openKeywordEditor(page);
    const input = editor.locator('#keywords-yellow');

    await input.fill('laser');
    await input.press('Enter');

    // Fail the verification fetch that follows the successful model saves.
    await page.evaluate(() => {
      const collection = window.navigatorApp.keywords.keywordmaps;
      const originalFetch = collection.fetch;
      let calls = 0;
      collection.fetch = function(options) {
        calls += 1;
        if (calls === 2) {
          options.error();
          return false;
        }
        return originalFetch.apply(this, arguments);
      };
    });

    await editor.locator('#keyword-editor-save-button').click();
    await expect(page.locator('md-gb-snackbar [part="label"]'))
      .toHaveText('Could not save keywords.');
    await expect(editor.locator('#keyword-editor-status')).toHaveText('Unsaved changes');
  });

  test('ignores empty or unknown keyword maps when saving', async ({ page }) => {
    const editor = await openKeywordEditor(page);

    const outcome = await page.evaluate(async () => {
      const view = window.navigatorApp.keywords.keyword_editor;
      const original = view.get_editor_keywords;

      // An empty snapshot resolves without touching storage.
      view.get_editor_keywords = () => ({});
      const empty = await new Promise((resolve) => {
        view.save_models().done(() => resolve('resolved')).fail(() => resolve('rejected'));
      });

      // Unknown style names are rejected instead of silently dropped.
      view.get_editor_keywords = () => ({missing: ['keyword']});
      const missing = await new Promise((resolve) => {
        view.save_models().done(() => resolve('resolved')).fail(() => resolve('rejected'));
      });

      view.get_editor_keywords = original;
      return {empty, missing};
    });

    expect(outcome).toEqual({empty: 'resolved', missing: 'rejected'});
    await expect(editor.locator('.keyword-editor-row')).toHaveCount(7);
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

    // Duplicate keywords are ignored case-insensitively.
    await input.fill('MACHINE LEARNING');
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

    // Clicking anywhere in the chip field focuses the entry field.
    await row.locator('.keyword-editor-field').click();
    await expect(input).toBeFocused();
  });

  test('does not commit a keyword during IME composition', async ({ page }) => {
    const editor = await openKeywordEditor(page);
    const row = editor.locator('.keyword-editor-row[data-name="yellow"]');
    const input = row.locator('#keywords-yellow');

    await input.fill('nihon');
    await input.evaluate((element) => {
      const event = new KeyboardEvent('keydown', {
        key: 'Enter',
        bubbles: true,
        cancelable: true,
      });
      Object.defineProperty(event, 'isComposing', {value: true});
      element.dispatchEvent(event);
    });

    await expect(row.locator('.keyword-editor-chip')).toHaveCount(0);
    await expect(input).toHaveValue('nihon');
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

  test('only turns pasted lists into chips', async ({ page }) => {
    const editor = await openKeywordEditor(page);
    const row = editor.locator('.keyword-editor-row[data-name="yellow"]');
    const input = row.locator('#keywords-yellow');

    // Single-value pastes keep the normal input behavior.
    await input.evaluate((element) => {
      const clipboardData = new DataTransfer();
      clipboardData.setData('text/plain', 'laser');
      element.dispatchEvent(new ClipboardEvent('paste', {
        bubbles: true,
        cancelable: true,
        clipboardData,
      }));
    });
    await expect(row.locator('.keyword-editor-chip')).toHaveCount(0);

    // Paste events without clipboard data are ignored.
    await input.evaluate((element) => {
      element.dispatchEvent(new Event('paste', {
        bubbles: true,
        cancelable: true,
      }));
    });
    await expect(row.locator('.keyword-editor-chip')).toHaveCount(0);
  });

  test('copies row keywords as a newline-separated list', async ({ page }) => {
    await page.context().grantPermissions(['clipboard-read', 'clipboard-write']);
    const editor = await openKeywordEditor(page);

    const row = editor.locator('.keyword-editor-row[data-name="yellow"]');
    const input = row.locator('#keywords-yellow');
    await expect(input).toBeEnabled();

    await input.fill('laser');
    await input.press('Enter');

    await row.locator('.keyword-editor-copy').click();
    await expect.poll(() => page.evaluate(() => navigator.clipboard.readText()))
      .toBe('laser');

    // Adding a chip refreshes the copy binding and its dynamic payload.
    await input.fill('machine learning');
    await input.press('Enter');
    await row.locator('.keyword-editor-copy').click();
    await expect.poll(() => page.evaluate(() => navigator.clipboard.readText()))
      .toBe('laser\nmachine learning');
  });

  test('skips copy binding before the UI is available', async ({ page }) => {
    await openKeywordEditor(page);

    const error = await page.evaluate(() => {
      const app = window.navigatorApp;
      const row = app.keywords.keyword_editor.children.first();
      const ui = app.ui;
      app.ui = null;
      try {
        row.bind_copy_action();
      } catch (exception) {
        return exception.message;
      } finally {
        app.ui = ui;
      }
      return null;
    });

    expect(error).toBeNull();
  });

  test('enables keyword rows added after the editor is ready', async ({ page }) => {
    const editor = await openKeywordEditor(page);

    await page.evaluate(() => {
      window.navigatorApp.keywords.keywordmaps.add({
        name: 'red',
        keywords: ['red keyword'],
        style: {backgroundColor: 'red'},
      });
    });

    const row = editor.locator('.keyword-editor-row[data-name="red"]');
    await expect(row.locator('#keywords-red')).toBeEnabled();
    await expect(row.locator('.keyword-editor-chip-text')).toHaveText(['red keyword']);
    await expect(row.locator('.keyword-editor-count')).toHaveText('1 keyword');
  });

  test('keeps rows usable after a collection reset', async ({ page }) => {
    const editor = await openKeywordEditor(page);

    await page.evaluate(() => {
      const collection = window.navigatorApp.keywords.keywordmaps;
      collection.reset(collection.models);
    });

    await expect(editor.locator('.keyword-editor-row')).toHaveCount(7);
    await expect(editor.locator('#keywords-yellow')).toBeEnabled();
    await expect(editor.locator('.keyword-editor-style').first())
      .toHaveCSS('background-color', 'rgb(255, 255, 153)');
  });

  test('cleans up when the editor is destroyed', async ({ page }) => {
    await openKeywordEditor(page);

    await page.evaluate(() => {
      window.navigatorApp.keywords.keyword_editor.destroy();
    });

    await expect(page.locator('#keyword-editor')).toHaveCount(0);
  });

  test('ignores keyword events while loading', async ({ page }) => {
    await openKeywordEditor(page);

    const state = await page.evaluate(() => {
      const view = window.navigatorApp.keywords.keyword_editor;
      const before = {
        dirty: view.dirty,
        version: view.edit_version,
        status: document.querySelector('#keyword-editor-status').textContent,
      };

      // These events are irrelevant until the initial fetch has completed.
      view.loading = true;
      view.on_keyword_added({get: () => 'yellow'});
      view.on_keywords_changed();
      view.on_keywords_reset();
      view.loading = false;

      return {
        before,
        after: {
          dirty: view.dirty,
          version: view.edit_version,
          status: document.querySelector('#keyword-editor-status').textContent,
        },
      };
    });

    expect(state.after).toEqual(state.before);
  });

  test('ignores blank keywords and invalid removals', async ({ page }) => {
    await openKeywordEditor(page);

    const state = await page.evaluate(() => {
      const view = window.navigatorApp.keywords.keyword_editor;
      const row = view.children.first();
      const before = row.get_keywords();

      row.add_keywords(['', '   ']);
      row.remove_keyword(-1);
      row.remove_keyword(99);

      return {
        before,
        after: row.get_keywords(),
        chips: row.el.querySelectorAll('.keyword-editor-chip').length,
      };
    });

    expect(state.after).toEqual(state.before);
    expect(state.chips).toBe(state.before.length);
  });

  test('highlights query keywords when results are ready', async ({ page }) => {
    await openKeywordEditor(page);

    await page.evaluate(() => {
      const app = window.navigatorApp;
      const content = document.createElement('div');
      content.id = 'keyword-highlight-test';
      content.className = 'keyword';
      content.textContent = 'laser optic';
      document.body.appendChild(content);

      app.metadata.set('keywords', ['laser']);
      app.trigger('results:ready');
    });

    await expect(page.locator('#keyword-highlight-test .keyword-light-yellow'))
      .toHaveText('laser');
  });

  test('requires the keywords module', async ({ page }) => {
    await openNavigator(page);

    await page.evaluate(() => {
      window.navigatorApp.keywords.module_available = false;
    });
    await page.locator('#project-workspace-tab-keywords').click();

    await expect(page.locator('md-gb-snackbar [part="label"]'))
      .toContainText('not available to your account');
    await expect(page.locator('#project-workspace-tab-keywords')).not.toHaveClass(/active/);
  });
});
