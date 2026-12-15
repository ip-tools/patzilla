// (c) 2026 Andreas Motl <andreas.motl@ip-tools.org>
const { test, expect } = require('../coverage.fixture');
const { readFile } = require('node:fs/promises');
const {
  chooserName,
  waitForActiveProject,
  openOrganizationWorkspace,
  openProjectWorkspace,
  openNewProject,
  createProject,
} = require('../project-helpers');

test.use({ storageState: { cookies: [], origins: [] } });

async function openNavigator(page) {
  const response = await page.goto('/navigator/');
  expect(response?.ok()).toBe(true);
  await expect(page.locator('#querybuilder-area')).toBeVisible();
}

async function openOrganizationSettings(page) {
  await openOrganizationWorkspace(page);
  await page.locator('#organization-workspace-tab-settings').click();
  await expect(page.locator('#organization-workspace-pane-settings')).toBeVisible();
}

test('switches between organization and project workspaces', async ({ page }) => {
  await openNavigator(page);

  await openOrganizationWorkspace(page);
  await expect(page.locator('#project-organization')).toHaveAttribute('aria-current', 'page');
  await expect(page.locator(chooserName)).not.toHaveAttribute('aria-current', 'page');
  await expect(page.locator('#organization-workspace-pane-overview')).toBeVisible();
  await expect(page.locator('#organization-overview-name')).toHaveText('default');

  await openProjectWorkspace(page);
  await expect(page.locator(chooserName)).toHaveAttribute('aria-current', 'page');
  await expect(page.locator('#project-organization')).not.toHaveAttribute('aria-current', 'page');
  await expect(page.locator('#project-workspace-pane-search')).toBeVisible();
});

test('returns to the project workspace from the header search action', async ({ page }) => {
  await openNavigator(page);
  await openOrganizationWorkspace(page);

  await page.locator('.header-search').click();
  await expect(page.locator('#project-workspace')).toBeVisible();
  await expect(page.locator('#organization-workspace')).toBeHidden();
  await expect(page.locator('#project-workspace-tab-search')).toHaveClass(/active/);
  await expect(page.locator('#project-workspace-pane-search')).toBeVisible();
});

test('navigates the organization tabs with pointer and keyboard', async ({ page }) => {
  await openNavigator(page);
  await openOrganizationWorkspace(page);

  const tabs = page.locator('[data-organization-tab]');
  const labels = ['Overview', 'Repositories', 'Settings'];
  const icons = ['dashboard', 'folder', 'settings'];
  for (const [index, label] of labels.entries()) {
    await expect(tabs.nth(index)).toContainText(label);
    await expect(tabs.nth(index).locator('.material-icons')).toHaveText(icons[index]);
  }

  await page.locator('#organization-workspace-tab-repositories').click();
  await expect(page.locator('#organization-workspace-pane-repositories')).toBeVisible();
  await expect(page.locator('#organization-workspace-pane-overview')).toBeHidden();

  await page.locator('#organization-workspace-tab-settings').click();
  await expect(page.locator('#organization-workspace-pane-settings')).toBeVisible();

  // Home and arrow keys cycle through the organization tabs.
  await page.locator('#organization-workspace-tab-settings').press('Home');
  await expect(page.locator('#organization-workspace-tab-overview')).toHaveClass(/active/);
  await expect(page.locator('#organization-workspace-pane-overview')).toBeVisible();

  await page.locator('#organization-workspace-tab-overview').focus();
  await page.keyboard.press('ArrowRight');
  await expect(page.locator('#organization-workspace-tab-repositories')).toHaveClass(/active/);
  await expect(page.locator('#organization-workspace-pane-repositories')).toBeVisible();
});

test('lists projects and opens them from the repositories tab', async ({ page }) => {
  await openNavigator(page);
  await createProject(page, 'Alpha');
  await createProject(page, 'Beta');

  await openOrganizationWorkspace(page);
  await expect(page.locator('#organization-project-count')).toHaveText(/^[2-9]\d*$/);
  await expect(page.locator('#organization-overview-projects')).toContainText('Alpha');
  await expect(page.locator('#organization-overview-projects')).toContainText('Beta');

  await page.locator('#organization-workspace-tab-repositories').click();
  const repositories = page.locator('#organization-repositories-projects');
  await expect(repositories.locator('.organization-project-row').first()).toBeVisible();

  await repositories.locator('.organization-project-name[data-project-open="Alpha"]').click();
  await expect(page.locator('#project-workspace')).toBeVisible();
  await waitForActiveProject(page, 'Alpha');
});

test('creates projects on the dedicated page', async ({ page }) => {
  await openNavigator(page);
  await createProject(page, 'Alpha');

  await openNewProject(page);
  await expect(page.locator('#organization-workspace .workspace-header')).toBeHidden();

  // Empty and duplicate names are rejected inline.
  await page.locator('#organization-project-create').click();
  await expect(page.locator('#organization-project-error')).toHaveText(
    'Project name must not be empty.'
  );

  await page.locator('#organization-project-name').fill('Alpha');
  await page.locator('#organization-project-create').click();
  await expect(page.locator('#organization-project-error')).toHaveText(
    'Project name already exists.'
  );

  await page.locator('#organization-project-name').fill('Beta');
  await page.locator('#organization-project-create').click();
  await waitForActiveProject(page, 'Beta');
  await expect(page.locator('#project-workspace-pane-search')).toBeVisible();
});

test('cancels project creation', async ({ page }) => {
  await openNavigator(page);
  await openNewProject(page);

  await page.locator('[data-organization-action="cancel-project"]').click();
  await expect(page.locator('#organization-workspace-pane-repositories')).toBeVisible();
  await expect(page.locator('#organization-workspace .workspace-header')).toBeVisible();
});

test('groups database actions into the organization danger zone', async ({ page }) => {
  await openNavigator(page);
  await openOrganizationSettings(page);

  const dangerZone = page.locator('#organization-workspace .settings-danger-zone');
  await expect(dangerZone.locator('.settings-section-title')).toHaveText('Danger Zone');
  await expect(dangerZone.locator('#data-import-button')).toContainText('Import database');
  await expect(dangerZone.locator('#data-export-button')).toContainText('Export database');
  await expect(dangerZone.locator('#database-wipe-button')).toContainText('Wipe database');
});

test('exports a database backup from the organization settings', async ({ page }) => {
  await openNavigator(page);
  await openOrganizationSettings(page);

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

  await openOrganizationSettings(page);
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

  await openOrganizationSettings(page);
  await page.locator('#data-import-button').click();

  const dialog = page.locator('md-dialog');
  await expect(dialog).toBeVisible();
  const [chooser] = await Promise.all([
    page.waitForEvent('filechooser'),
    dialog.locator('[value="confirm"]').click(),
  ]);

  expect(chooser.isMultiple()).toBe(false);
  expect(await page.evaluate(() => window.__deactivateCalls)).toBe(1);
});

test('cancels and confirms database wipe', async ({ page }) => {
  await openNavigator(page);

  await page.evaluate(() => {
    window.__resetCalls = [];
    window.navigatorApp.storage.dbreset = (options) => {
      window.__resetCalls.push(options);
    };
  });

  await openOrganizationSettings(page);
  await page.locator('#database-wipe-button').click();

  let dialog = page.locator('md-dialog');
  await expect(dialog).toBeVisible();
  await expect(dialog).toContainText('All data will be lost.');
  await dialog.locator('[value="close"]').click();
  await expect(dialog).toBeHidden();
  expect(await page.evaluate(() => window.__resetCalls)).toEqual([]);

  await page.locator('#database-wipe-button').click();
  dialog = page.locator('md-dialog');
  await expect(dialog).toBeVisible();
  await dialog.locator('[value="confirm"]').click();
  await expect(dialog).toBeHidden();

  expect(await page.evaluate(() => window.__resetCalls))
    .toEqual([{ shutdown_gui: true }]);
});
