// (c) 2014-2026 Andreas Motl <andreas.motl@ip-tools.org>
const { test, expect } = require('../coverage.fixture');
const {
  chooserName,
  projectList,
  createProject,
  switchProject,
} = require('../project-helpers');

test.use({ storageState: { cookies: [], origins: [] } });

const settingsTab = '#project-workspace-tab-settings';

async function openNavigator(page) {
  const response = await page.goto('/navigator/');
  expect(response?.ok()).toBe(true);
  await expect(page.locator(chooserName)).toBeVisible();
  await expect(page.locator('#querybuilder-area')).toBeVisible();
}

async function openSettings(page) {
  await page.locator(settingsTab).click();
  await expect(page.locator('#project-workspace-pane-settings')).toBeVisible();
}

async function projectId(page) {
  return page.evaluate(() => window.navigatorApp.project.id);
}

async function storedProject(page, id) {
  // Read the datastore to wait for a save or deletion. Do not modify it.
  return page.evaluate(async (projectId) => {
    const dump = await window.navigatorApp.storage.dump();
    return dump.database[`Project/${projectId}`] || null;
  }, id);
}

test.beforeEach(async ({ page }) => {
  await openNavigator(page);
});

test('does not underline the project name on hover', async ({ page }) => {
  const projectName = page.locator(chooserName);
  await projectName.hover();
  await expect(projectName).toHaveCSS('text-decoration-line', 'none');
});

test('places project creation in the organization workspace', async ({ page }) => {
  await page.locator('#project-organization').click();
  await page.locator('#organization-workspace-tab-repositories').click();

  const create = page.locator(
    '#organization-workspace-pane-repositories [data-organization-action="new-project"]'
  );
  await expect(create).toHaveCount(1);
  await expect(create).toContainText('New project');
  await expect(page.locator('#menu-region #project-create-button')).toHaveCount(0);
  await expect(page.locator('#settings-panel #project-create-button')).toHaveCount(0);
});

test('groups project data actions into a danger zone', async ({ page }) => {
  await openSettings(page);

  const dangerZone = page.locator('#project-workspace .settings-danger-zone');
  await expect(dangerZone.locator('.settings-section-title')).toHaveText('Danger Zone');
  await expect(dangerZone.locator('#project-delete-button')).toContainText('Delete current project');
  await expect(dangerZone.locator('#project-import-button')).toContainText('Import from JSON file');
  await expect(dangerZone.locator('#project-export-button')).toContainText('Export to JSON file');

  const features = page.locator('.settings-section').filter({ hasText: 'Features' });
  await expect(features.locator('#mode-seen-fade')).toHaveCount(1);
  await expect(features).toContainText('Fade »seen« documents');

  const alignment = await features.evaluate((section) => {
    const left = (selector) => section.querySelector(selector).getBoundingClientRect().left;
    return {
      heading: left('.settings-section-title'),
      toggle: left('#mode-seen-fade-button'),
      description: left('.form-text'),
    };
  });
  expect(Math.abs(alignment.toggle - alignment.heading)).toBeLessThan(2);
  expect(Math.abs(alignment.description - alignment.heading)).toBeLessThan(2);
});

test('renders the organization name as text', async ({ page }) => {
  const name = '<strong>Research & Development</strong>';
  await page.evaluate((organization) => {
    const app = window.navigatorApp;
    app.options.config.set('context', organization, { silent: true });
    app.projectChooserView.render();
  }, name);
  await expect(page.locator('#project-organization')).toHaveText(name);
});

test('creates projects, switches between them, and reloads their list', async ({
  page,
}) => {
  await createProject(page, 'Alpha');
  await createProject(page, 'Beta');

  await switchProject(page, 'Alpha');
  await switchProject(page, 'Beta');

  // Start from the base URL rather than assuming the selected project is
  // restored from the current URL.
  await openNavigator(page);
  await switchProject(page, 'Alpha');
  await switchProject(page, 'Beta');
});

test('validates empty and duplicate names during creation', async ({ page }) => {
  await createProject(page, 'Alpha');

  await page.locator('#project-organization').click();
  await page.locator('#organization-workspace-tab-repositories').click();
  await page.locator(
    '#organization-workspace-pane-repositories [data-organization-action="new-project"]'
  ).click();

  const input = page.locator('#organization-project-name');
  const error = page.locator('#organization-project-error');

  await page.locator('#organization-project-create').click();
  await expect(error).toHaveText('Project name must not be empty.');

  await input.fill('Alpha');
  await page.locator('#organization-project-create').click();
  await expect(error).toHaveText('Project name already exists.');

  await input.fill('Beta');
  await page.locator('#organization-project-create').click();

  await page.waitForFunction((expectedName) => {
    const app = window.navigatorApp;
    return Boolean(
      app?.project &&
        app.project.get('name') === expectedName &&
        app.options.config.get('project') === expectedName
    );
  }, 'Beta');
  await expect(page.locator(chooserName)).toHaveText('Beta');
});

test('renames a project from the settings panel', async ({ page }) => {
  await createProject(page, 'Alpha');
  await createProject(page, 'Beta');
  const id = await projectId(page);

  await openSettings(page);
  const input = page.locator('#project-settings-name');
  const button = page.locator('#project-rename-button');
  const error = page.locator('#project-rename-error');

  await expect(input).toHaveValue('Beta');

  // Unrelated model changes must preserve an unfinished rename.
  await input.fill('Gamma');
  await page.locator('#mode-seen-fade-button').click();
  await expect(input).toHaveValue('Gamma');

  // A same-project reload must keep the unfinished draft too.
  await page.evaluate(() => {
    window.__basketReloaded = false;
    window.navigatorApp.once('basket:activated', () => {
      window.__basketReloaded = true;
    });
    window.navigatorApp.project_reload();
  });
  await page.waitForFunction(() => window.__basketReloaded === true);
  await expect(input).toHaveValue('Gamma');

  await input.fill('Alpha');
  await button.click();
  await expect(error).toHaveText('Project name already exists.');
  await expect(input).toHaveClass(/is-invalid/);

  await input.fill('');
  await button.click();
  await expect(error).toHaveText('Project name must not be empty.');

  await input.fill('Gamma');
  await button.click();
  await expect(page.locator(chooserName)).toHaveText('Gamma');
  await expect(error).toHaveText('');
  await expect(input).toHaveValue('Gamma');

  await expect
    .poll(async () => (await storedProject(page, id))?.name)
    .toBe('Gamma');

  // The renamed project survives switching and reloading.
  await switchProject(page, 'Alpha');
  await switchProject(page, 'Gamma');
  expect(await projectId(page)).toBe(id);

  await openNavigator(page);
  await switchProject(page, 'Gamma');
  expect(await projectId(page)).toBe(id);
});

test('cancels and confirms project deletion', async ({ page }) => {
  await createProject(page, 'Alpha');
  await createProject(page, 'Beta');
  const betaId = await projectId(page);

  await openSettings(page);
  await page.locator('#project-delete-button').click();

  var dialog = page.locator('md-dialog');
  await expect(dialog).toContainText('Beta');
  await dialog.locator('[value="close"]').click();
  await expect(dialog).toBeHidden();

  await page.waitForFunction((expectedName) => {
    const app = window.navigatorApp;
    return Boolean(
      app?.project &&
        app.project.get('name') === expectedName &&
        app.options.config.get('project') === expectedName
    );
  }, 'Beta');
  expect((await storedProject(page, betaId))?.name).toBe('Beta');

  await openSettings(page);
  await page.locator('#project-delete-button').click();

  dialog = page.locator('md-dialog');
  await expect(dialog).toContainText('Beta');
  await dialog.locator('[value="confirm"]').click();

  await expect
    .poll(async () => await storedProject(page, betaId))
    .toBeNull();

  await switchProject(page, 'Alpha');

  await openNavigator(page);
  await page.locator(`${projectList} > button`).click();
  await expect(
    page
      .locator(`${projectList} .dropdown-menu a`)
      .filter({ has: page.getByText('Beta', { exact: true }) })
  ).toHaveCount(0);
});
