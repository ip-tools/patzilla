// (c) 2026 Andreas Motl <andreas.motl@ip-tools.org>
// Shared project and organization navigation helpers for browser tests.
const { expect } = require('@playwright/test');

const chooserName = '#project-chooser-name';
const projectList = '#project-chooser-list';

async function waitForActiveProject(page, name) {
  await page.waitForFunction((expectedName) => {
    const app = window.navigatorApp;
    return Boolean(
      app?.project &&
        app.project.get('name') === expectedName &&
        app.options.config.get('project') === expectedName
    );
  }, name);

  await expect(page.locator(chooserName)).toHaveText(name);
}

async function openOrganizationWorkspace(page) {
  await page.locator('#project-organization').click();
  await expect(page.locator('#organization-workspace')).toBeVisible();
  await expect(page.locator('#project-workspace')).toBeHidden();
}

async function openProjectWorkspace(page) {
  await page.locator(chooserName).click();
  await expect(page.locator('#project-workspace')).toBeVisible();
  await expect(page.locator('#organization-workspace')).toBeHidden();
}

async function openNewProject(page) {
  await openOrganizationWorkspace(page);
  await page.locator('#organization-workspace-tab-repositories').click();
  await page.locator('#organization-workspace-pane-repositories [data-organization-action="new-project"]').click();
  await expect(page.locator('#organization-workspace-pane-project-new')).toBeVisible();
}

async function createProject(page, name) {
  await openNewProject(page);
  await page.locator('#organization-project-name').fill(name);
  await page.locator('#organization-project-create').click();
  await waitForActiveProject(page, name);
}

async function switchProject(page, name) {
  await page.locator(`${projectList} > button`).click();

  const entry = page
    .locator(`${projectList} .dropdown-menu a`)
    .filter({ has: page.getByText(name, { exact: true }) });

  await expect(entry).toHaveCount(1);
  await entry.click();
  await waitForActiveProject(page, name);
}

module.exports = {
  chooserName,
  projectList,
  waitForActiveProject,
  openOrganizationWorkspace,
  openProjectWorkspace,
  openNewProject,
  createProject,
  switchProject,
};
