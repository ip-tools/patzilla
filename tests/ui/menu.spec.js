const { test, expect } = require('./coverage.fixture');
const { readFile } = require('node:fs/promises');

test.use({ storageState: { cookies: [], origins: [] } });

async function openNavigator(page, { enableIfi = false } = {}) {
  // Capture application:ready before the application starts.
  await page.addInitScript(({ enableIfi }) => {
    let app;

    Object.defineProperty(window, 'navigatorApp', {
      configurable: true,
      get() {
        return app;
      },
      set(value) {
        app = value;

        if (!value || typeof value.once !== 'function') {
          return;
        }

        if (enableIfi) {
          const config = value.options.config;
          const enabled = config.get('datasources_enabled') || [];
          config.set('datasources_enabled', [...new Set([...enabled, 'ificlaims'])]);
        }

        value.once('application:ready', () => {
          // Let the other synchronous application:ready handlers finish.
          setTimeout(() => {
            window.__menuTestReady = true;
          }, 0);
        });
      },
    });
  }, { enableIfi });

  const response = await page.goto('/navigator/');
  expect(response && response.ok()).toBeTruthy();

  await page.waitForFunction(() => window.__menuTestReady === true);
  await expect(page.locator('#menu-region .menu-opener')).toBeVisible();
}

async function openMenu(page) {
  const menu = page.locator('#menu-region .dropdown-menu');
  if (!(await menu.isVisible())) {
    await page.locator('#menu-region .menu-opener').click();
  }
  await expect(menu).toBeVisible();
}

async function openAccountMenu(page) {
  const menu = page.locator('.header-account .dropdown-menu');
  if (!(await menu.isVisible())) {
    await page.locator('.header-account-button').click();
  }
  await expect(menu).toBeVisible();
}

async function renderMenuWith(page, flags) {
  await page.evaluate(({ keywords, storage, ificlaims }) => {
    const app = window.navigatorApp;
    const config = app.options.config;

    const components = (config.get('component_list') || [])
      .filter((name) => name !== 'keywords' && name !== 'storage');
    if (keywords) components.push('keywords');
    if (storage) components.push('storage');

    const datasources = (config.get('datasources_enabled') || [])
      .filter((name) => name !== 'ificlaims');
    if (ificlaims) datasources.push('ificlaims');

    config.set({
      component_list: components,
      datasources_enabled: datasources,
    });

    const header = app.mainView.getRegion('header').currentView;
    const currentMenu = header.getRegion('menu').currentView;
    header.showChildView('menu', new currentMenu.constructor());
  }, flags);
}

test.describe('menu content', () => {
  for (const keywords of [false, true]) {
    for (const storage of [false, true]) {
      for (const ificlaims of [false, true]) {
        test(`renders keywords=${keywords}, storage=${storage}, ificlaims=${ificlaims}`, async ({ page }) => {
          await openNavigator(page);
          await renderMenuWith(page, { keywords, storage, ificlaims });

          const menu = page.locator('#menu-region .dropdown-menu');

          await expect(menu.locator('.action-keyword-editor')).toHaveCount(0);
          await expect(menu.locator('#data-import-button'))
            .toHaveCount(storage ? 1 : 0);
          await expect(menu.locator('#data-import-file'))
            .toHaveCount(storage ? 1 : 0);
          await expect(menu.locator('#data-export-button'))
            .toHaveCount(storage ? 1 : 0);
          await expect(menu.locator('#database-wipe-button'))
            .toHaveCount(storage ? 1 : 0);
          await expect(menu.locator('.dropdown-header', { hasText: 'Database' }))
            .toHaveCount(storage ? 1 : 0);
          await expect(menu.locator('.action-help-ificlaims'))
            .toHaveCount(ificlaims ? 1 : 0);

          await expect(menu.locator('.dropdown-header', { hasText: 'Actions' }))
            .toHaveCount(0);
          await expect(menu.locator('.action-fullscreen')).toHaveCount(0);
          await expect(menu.locator('.action-help-shortcuts')).toHaveCount(1);
          await expect(menu.locator('.report-issue-feature')).toHaveCount(0);
          await expect(menu.locator('.report-issue-problem')).toHaveCount(0);
          await expect(menu.locator('a[href="/logout"]')).toHaveCount(0);
        });
      }
    }
  }
});

test.describe('header actions', () => {
  test('shows an enabled search action', async ({ page }) => {
    await openNavigator(page);

    const search = page.locator('.header-search');
    await expect(search).toBeVisible();
    await expect(search).toBeEnabled();
    await expect(search).toHaveAttribute('aria-label', 'Search');
    await expect(search).toHaveAttribute('title', 'Search');
  });

  test('shows search activity in the header search action', async ({ page }) => {
    await openNavigator(page);

    const search = page.locator('.header-search');
    const icon = search.locator('.material-icons');
    const spinner = search.locator('.header-search-spinner');
    const startIcon = page.locator('.btn-query-perform .glyphicon-search');

    await expect(icon).toBeVisible();
    await expect(icon).toHaveText('search');
    await expect(spinner).toBeHidden();
    await expect(startIcon).toBeVisible();

    const center = (locator) => locator.evaluate((element) => {
      const box = element.getBoundingClientRect();
      return { x: box.x + box.width / 2, y: box.y + box.height / 2 };
    });
    const iconCenter = await center(icon);

    await page.evaluate(() => window.navigatorApp.ui.indicate_activity(true));
    await expect(icon).toBeHidden();
    await expect(spinner).toBeVisible();
    await expect(startIcon).toBeVisible();

    // The spinner replaces the icon and rotates in place, without orbiting.
    const firstCenter = await center(spinner);
    expect(Math.abs(firstCenter.x - iconCenter.x)).toBeLessThan(1);
    expect(Math.abs(firstCenter.y - iconCenter.y)).toBeLessThan(1);
    await page.waitForTimeout(250);
    const secondCenter = await center(spinner);
    expect(Math.abs(firstCenter.x - secondCenter.x)).toBeLessThan(1);
    expect(Math.abs(firstCenter.y - secondCenter.y)).toBeLessThan(1);

    await page.evaluate(() => window.navigatorApp.ui.indicate_activity(false));
    await expect(icon).toBeVisible();
    await expect(spinner).toBeHidden();
    await expect(startIcon).toBeVisible();
  });

  test('hides the search action in liveview and print modes', async ({ page }) => {
    await openNavigator(page);

    const search = page.locator('.header-search');
    for (const mode of ['liveview', 'print']) {
      await page.evaluate((nextMode) => {
        document.querySelectorAll('.do-not-print, .non-liveview')
          .forEach((element) => element.style.removeProperty('display'));
        window.navigatorApp.options.config.set('mode', nextMode);
        window.navigatorApp.ui.do_element_visibility();
      }, mode);
      await expect(search).toBeHidden();
    }
  });

  test('opens the account menu with feedback and sign out actions', async ({ page }) => {
    await openNavigator(page);

    const account = page.locator('.header-account-button');
    await expect(account).toHaveAttribute(
      'aria-label',
      'Notifications and account'
    );

    const menu = page.locator('.header-account .dropdown-menu');
    await expect(menu).toBeHidden();
    await account.click();
    await expect(menu).toBeVisible();

    await expect(menu.locator('.dropdown-header', { hasText: 'Display' }))
      .toHaveCount(1);
    await expect(menu.locator('.action-fullscreen'))
      .toContainText('Enable fullscreen mode');
    await expect(menu.locator('.dropdown-header', { hasText: 'Feedback' }))
      .toHaveCount(1);
    await expect(menu.locator('.report-issue-feature'))
      .toContainText('Request feature');
    await expect(menu.locator('.report-issue-feature .material-icons'))
      .toHaveText('lightbulb');
    await expect(menu.locator('.report-issue-problem'))
      .toContainText('Report problem');
    await expect(menu.locator('.report-issue-problem .material-icons'))
      .toHaveText('feedback');

    const signOut = menu.locator('a[href="/logout"]');
    await expect(signOut).toContainText('Sign out');
  });
});

test.describe('menu actions', () => {
  test('opens and closes the dropdown', async ({ page }) => {
    await openNavigator(page);

    const opener = page.locator('#menu-region .menu-opener');
    const menu = page.locator('#menu-region .dropdown-menu');

    await expect(menu).toBeHidden();
    await opener.click();
    await expect(menu).toBeVisible();
    await opener.click();
    await expect(menu).toBeHidden();
  });

  test('initializes the help links', async ({ page }) => {
    await openNavigator(page, { enableIfi: true });
    await openMenu(page);

    for (const [selector, pathname] of [
      ['.action-help-shortcuts', '/navigator/help/hotkeys'],
      ['.action-help-ificlaims', '/navigator/help/ificlaims'],
    ]) {
      const link = page.locator(`#menu-region ${selector}`);
      await expect(link).toBeVisible();
      await expect(link).toHaveAttribute('target', '_blank');
      await expect.poll(() => link.evaluate((element) => (
        new URL(element.href).pathname
      ))).toBe(pathname);
    }
  });

  test('opens the keyword editor in the keywords tab', async ({ page }) => {
    await openNavigator(page);

    await page.evaluate(() => {
      window.navigatorApp.keywords.module_available = true;
    });

    await page.locator('#project-workspace-tab-keywords').click();

    const editor = page.locator('#keyword-editor');
    await expect(editor).toBeVisible();
    await expect(editor).toHaveAttribute('data-ready', 'true');
    await expect(page.locator('#project-workspace-tab-keywords')).toHaveClass(/active/);
    await expect(page.locator('#project-workspace-pane-keywords')).toBeVisible();
    await expect(editor.locator('#keyword-editor-label')).toHaveText('Keyword editor');
    await expect(editor.locator('.keyword-editor-row')).toHaveCount(7);
    await expect(editor.locator('.keyword-editor-row').first()).toContainText('yellow');
    await expect(editor.locator('#keywords-yellow')).toBeEnabled();

    await page.locator('#project-workspace-tab-search').click();
    await expect(editor).toBeHidden();
  });

  test('saves keyword maps from the keywords panel', async ({ page }) => {
    await openNavigator(page);

    await page.evaluate(() => {
      window.navigatorApp.keywords.module_available = true;
    });

    await page.locator('#project-workspace-tab-keywords').click();

    const editor = page.locator('#keyword-editor');
    await expect(editor).toBeVisible();
    await expect(editor).toHaveAttribute('data-ready', 'true');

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
    await openNavigator(page);
    await page.evaluate(() => {
      window.navigatorApp.keywords.module_available = true;
    });
    await page.locator('#project-workspace-tab-keywords').click();

    const row = page.locator('.keyword-editor-row[data-name="yellow"]');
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
    await openNavigator(page);
    await page.evaluate(() => {
      window.navigatorApp.keywords.module_available = true;
    });
    await page.locator('#project-workspace-tab-keywords').click();

    const row = page.locator('.keyword-editor-row[data-name="yellow"]');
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
    await openNavigator(page);
    await page.evaluate(() => {
      window.navigatorApp.keywords.module_available = true;
    });
    await page.locator('#project-workspace-tab-keywords').click();

    const row = page.locator('.keyword-editor-row[data-name="yellow"]');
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
    await openNavigator(page);
    await page.evaluate(() => {
      window.navigatorApp.keywords.module_available = true;
    });
    await page.locator('#project-workspace-tab-keywords').click();

    const editor = page.locator('#keyword-editor');
    await expect(editor).toHaveAttribute('data-ready', 'true');

    await page.evaluate(() => {
      window.navigatorApp.keywords.keywordmaps.add({
        name: 'red',
        keywords: [],
        style: {backgroundColor: 'red'},
      });
    });

    await expect(editor.locator('#keywords-red')).toBeEnabled();
  });

  for (const [selector, kind, title, remark, icon] of [
    ['.report-issue-feature', 'feature', 'Request feature', 'It would be cool, if ...', 'lightbulb'],
    ['.report-issue-problem', 'problem', 'Report problem', 'We experienced a problem with ...', 'feedback'],
  ]) {
    test(`opens the ${kind} report dialog without submitting`, async ({ page }) => {
      await openNavigator(page);
      await openAccountMenu(page);
      await page.locator(`.header-account ${selector}`).click();

      const dialog = page.locator('#issue-reporter-dialog');
      await expect(dialog).toBeVisible();
      await expect(dialog.locator('#issue-reporter-label')).toContainText(title);
      await expect(dialog.locator('#issue-reporter-label .material-icons'))
        .toHaveText(icon);
      await expect(dialog.locator('#issue-reporter-what')).toHaveValue(kind);
      await expect(dialog.locator('#issue-reporter-remark')).toHaveValue(remark);

      await dialog.getByRole('button', { name: 'Close', exact: true }).last().click();
      await expect(dialog).toBeHidden();
    });
  }

  test('exports a database backup', async ({ page }) => {
    await openNavigator(page);
    await openMenu(page);

    const [download] = await Promise.all([
      page.waitForEvent('download'),
      page.locator('#data-export-button').click(),
    ]);

    expect(download.suggestedFilename()).toMatch(/^ip-navigator-database_.*\.json$/);
    const backup = JSON.parse(await readFile(await download.path(), 'utf8'));
    expect(backup.metadata.type).toBe('patzilla.navigator.database');
    expect(backup.database).toEqual(expect.any(Object));
  });

  test('cancels database import', async ({ page }) => {
    await openNavigator(page);

    await page.evaluate(() => {
      window.__deactivateCalls = 0;
      window.navigatorApp.project_deactivate = () => {
        window.__deactivateCalls += 1;
      };
    });

    await openMenu(page);
    await page.locator('#data-import-button').click();

    const dialog = page.locator('md-dialog');
    await expect(dialog).toBeVisible();
    await expect(dialog).toContainText('Continue import operation?');
    await dialog.locator('[value="close"]').click();
    await expect(dialog).toBeHidden();
    expect(await page.evaluate(() => window.__deactivateCalls)).toBe(0);
  });

  test('confirms import and opens the file chooser', async ({ page }) => {
    await openNavigator(page);

    await page.evaluate(() => {
      window.__deactivateCalls = 0;
      window.navigatorApp.project_deactivate = () => {
        window.__deactivateCalls += 1;
      };
    });

    await openMenu(page);
    await page.locator('#data-import-button').click();

    const dialog = page.locator('md-dialog');
    await expect(dialog).toBeVisible();
    const [chooser] = await Promise.all([
      page.waitForEvent('filechooser'),
      dialog.locator('[value="confirm"]').click(),
    ]);

    expect(chooser.isMultiple()).toBe(false);
    expect(await page.evaluate(() => window.__deactivateCalls)).toBe(1);
    // Do not select a file or start an import.
  });

  test('cancels database wipe', async ({ page }) => {
    await openNavigator(page);

    await page.evaluate(() => {
      window.__resetCalls = [];
      window.navigatorApp.storage.dbreset = (options) => {
        window.__resetCalls.push(options);
      };
    });

    await openMenu(page);
    await page.locator('#database-wipe-button').click();

    const dialog = page.locator('md-dialog');
    await expect(dialog).toBeVisible();
    await expect(dialog).toContainText('All data will be lost.');
    await dialog.locator('[value="close"]').click(),
    await expect(dialog).toBeHidden();
    expect(await page.evaluate(() => window.__resetCalls)).toEqual([]);
  });

  test('confirms database wipe without clearing data', async ({ page }) => {
    await openNavigator(page);

    await page.evaluate(() => {
      window.__resetCalls = [];
      window.navigatorApp.storage.dbreset = (options) => {
        window.__resetCalls.push(options);
      };
    });

    await openMenu(page);
    await page.locator('#database-wipe-button').click();

    const dialog = page.locator('md-dialog');
    await expect(dialog).toBeVisible();
    await dialog.locator('[value="confirm"]').click(),
    await expect(dialog).toBeHidden();

    expect(await page.evaluate(() => window.__resetCalls))
      .toEqual([{ shutdown_gui: true }]);
  });

  test('requests fullscreen when supported', async ({ page }) => {
    await openNavigator(page);

    const supported = await page.evaluate(() => document.fullscreenEnabled);
    test.skip(!supported, 'Fullscreen is not enabled in this browser.');

    await openAccountMenu(page);
    const action = page.locator('.header-account .action-fullscreen');

    // Prevent the link's target="_blank" navigation without blocking its handler.
    await action.evaluate((element) => {
      element.addEventListener('click', (event) => event.preventDefault(), { once: true });
    });
    await action.click();

    await expect.poll(() => page.evaluate(() => Boolean(document.fullscreenElement)))
      .toBe(true);
    await page.evaluate(() => document.exitFullscreen());
  });
});
