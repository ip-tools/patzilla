// (c) 2014-2026 Andreas Motl <andreas.motl@ip-tools.org>
const { test, expect } = require('./coverage.fixture');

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

async function renderMenuWith(page, { ificlaims }) {
  await page.evaluate(({ ificlaims }) => {
    const app = window.navigatorApp;
    const config = app.options.config;

    const datasources = (config.get('datasources_enabled') || [])
      .filter((name) => name !== 'ificlaims');
    if (ificlaims) datasources.push('ificlaims');

    config.set({
      datasources_enabled: datasources,
    });

    const header = app.mainView.getRegion('header').currentView;
    const currentMenu = header.getRegion('menu').currentView;
    header.showChildView('menu', new currentMenu.constructor());
  }, { ificlaims });
}

test.describe('menu content', () => {
  for (const ificlaims of [false, true]) {
    test(`renders the help links with ificlaims=${ificlaims}`, async ({ page }) => {
      await openNavigator(page);
      await renderMenuWith(page, { ificlaims });

      const menu = page.locator('#menu-region .dropdown-menu');

      await expect(menu.locator('.action-keyword-editor')).toHaveCount(0);
      await expect(menu.locator('#project-create-button')).toHaveCount(0);
      await expect(menu.locator('#data-import-button')).toHaveCount(0);
      await expect(menu.locator('#data-import-file')).toHaveCount(0);
      await expect(menu.locator('#data-export-button')).toHaveCount(0);
      await expect(menu.locator('#database-wipe-button')).toHaveCount(0);
      await expect(menu.locator('.dropdown-header', { hasText: 'Project' }))
        .toHaveCount(0);
      await expect(menu.locator('.dropdown-header', { hasText: 'Database' }))
        .toHaveCount(0);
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
