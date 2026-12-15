// (c) 2014-2026 Andreas Motl <andreas.motl@ip-tools.org>
const { test, expect } = require('../coverage.fixture');

test.use({ storageState: { cookies: [], origins: [] } });

const editor = '#project-name-editor .editable-container';
const basketEditor = '#basket-editor';
const projectList = '#project-chooser-list';
const editTab = '#project-workspace-tab-edit';
const searchTab = '#project-workspace-tab-search';
const exportTab = '#project-workspace-tab-export';

async function openNavigator(page) {
  const response = await page.goto('/navigator/');
  expect(response?.ok()).toBe(true);
  await expect(page.locator('#querybuilder-area')).toBeVisible();
}

async function createProject(page, name) {
  await page.locator('#menu-region .menu-opener').click();
  await page.locator('#project-create-button').click();
  await expect(page.locator(editor)).toBeVisible();
  await page.locator(`${editor} .editable-input input`).fill(name);
  await page.locator(`${editor} .editable-submit`).click();

  await page.waitForFunction((expectedName) => {
    const app = window.navigatorApp;
    return Boolean(
      app?.project &&
      app.project.get('name') === expectedName &&
      app.options.config.get('project') === expectedName
    );
  }, name);
  await expect(page.locator('#project-chooser-name')).toHaveText(name);
}

async function switchProject(page, name) {
  await page.locator(`${projectList} > button`).click();

  const entry = page
    .locator(`${projectList} .dropdown-menu a`)
    .filter({ has: page.getByText(name, { exact: true }) });

  await expect(entry).toHaveCount(1);
  await entry.click();
  await page.waitForFunction((expectedName) => {
    const app = window.navigatorApp;
    return Boolean(
      app?.project &&
      app.project.get('name') === expectedName &&
      app.options.config.get('project') === expectedName
    );
  }, name);
  await expect(page.locator('#project-chooser-name')).toHaveText(name);
}

async function pasteNumbers(page, text) {
  await page.locator(editTab).click();
  await expect(page.locator('#project-workspace-pane-edit')).toBeVisible();
  await expect(page.locator(basketEditor)).toBeVisible();

  await page.locator('#basket-editor-input').evaluate((element, clipboardText) => {
    const clipboardData = new DataTransfer();
    clipboardData.setData('text/plain', clipboardText);
    element.dispatchEvent(new ClipboardEvent('paste', {
      bubbles: true,
      cancelable: true,
      clipboardData,
    }));
  }, text);
}

async function prepareExport(page) {
  await createProject(page, 'Export test');
  await pasteNumbers(page, 'EP1000000A1');
  await expect(page.locator('.basket-entry-count')).toHaveText('1');

  // Isolate panel mechanics from live-view URL generation.
  await page.evaluate(() => {
    window.navigatorApp.basketModel.get_numberlist_url_liveview = () =>
      Promise.resolve('https://example.test/shared');
  });

  await page.locator(exportTab).click();
  await expect(page.locator('#project-workspace-pane-export')).toBeVisible();
  await expect(page.locator('#export-dialog')).toBeVisible();
}

test.beforeEach(async ({ page }) => {
  await openNavigator(page);
});

test('does not export an empty basket', async ({ page }) => {
  await expect(page.locator('.basket-entry-count')).toHaveText('0');
  await page.locator(exportTab).click();

  const label = page.locator('md-gb-snackbar [part="label"]');
  await expect(label).toBeVisible();
  await expect(label).toHaveText(
    "An empty collection can't be exported, please add some documents."
  );
  await expect(page.locator('#project-workspace-pane-export')).toBeHidden();
});

test('refreshes the export panel after switching projects', async ({ page }) => {
  test.slow();

  await createProject(page, 'Alpha');
  await pasteNumbers(page, 'EP1000000A1');
  await createProject(page, 'Beta');
  await pasteNumbers(page, 'US1234567A');

  await switchProject(page, 'Alpha');
  await page.locator(exportTab).click();

  const dialog = page.locator('#export-dialog');
  const display = dialog.locator('label[for="export-format-display"]');
  await expect(dialog.locator('#export-dialog-label')).toHaveText('Export');
  await display.click();
  await expect(dialog.locator('#result-content-rated')).toHaveValue('EP1000000A1');

  // Keep Export open while replacing the project, then use its content.
  await switchProject(page, 'Beta');
  await expect(page.locator('#project-workspace-tab-export')).toHaveClass(/active/);
  await expect(dialog.locator('#export-dialog-label')).toHaveText('Export');
  await expect(dialog.locator('#export-dialog-label')).not.toContainText('Beta');
  await expect(dialog.locator('#result-content-rated')).toHaveValue('US1234567A');
});

test('keeps a valid external link when a refresh fails', async ({ page }) => {
  const errors = [];
  page.on('pageerror', (error) => errors.push(error.message));

  await prepareExport(page);
  const dialog = page.locator('#export-dialog');
  const external = dialog.locator('#share-link-external');
  await expect(external).toHaveValue('https://example.test/shared');

  await page.evaluate(() => {
    window.navigatorApp.basketModel.get_numberlist_url_liveview = () =>
      Promise.reject(new Error('forced failure'));
    window.navigatorApp.exporter.update_expiration_time();
  });

  // A failed refresh with unchanged inputs must not drop the usable link.
  await expect(external).toHaveValue('https://example.test/shared');
  expect(errors).toEqual([]);
});

test('invalidates export while a replacement project loads', async ({ page }) => {
  await prepareExport(page);

  const dialog = page.locator('#export-dialog');
  const send = dialog.locator('#export-dialog-send-button');
  const linkCopy = dialog.locator('#share-link-external-copy');
  const status = dialog.locator('#export-dialog-status-text');

  await expect(send).toBeEnabled();
  await expect(linkCopy).toBeEnabled();

  await page.evaluate(() => window.navigatorApp.exporter.on_project_load());
  await expect(send).toBeDisabled();
  await expect(linkCopy).toBeDisabled();

  await page.evaluate(() => window.navigatorApp.exporter.prepare_panel());
  await expect(send).toBeEnabled();
  await expect(linkCopy).toBeEnabled();

  // Submission must reject a panel prepared for another project.
  await page.evaluate(() => {
    window.navigatorApp.exporter.prepared_project_id = 'stale-project';
  });
  await send.click();
  await expect(status).toHaveText('Project changed. Please reopen Export.');
});

test('updates document content when the panel is reopened', async ({ page }) => {
  await prepareExport(page);

  const dialog = page.locator('#export-dialog');
  const display = dialog.locator('label[for="export-format-display"]');
  const share = dialog.locator('label[for="export-format-link-embed"]');

  await expect(dialog.locator('#export-dialog-label')).toHaveText('Export');
  await expect(dialog.locator('#export-dialog-send-button')).toBeVisible();
  await expect(dialog.locator('.export-footer')).toBeVisible();

  // The export panel fills the page and pins its footer to the bottom.
  const panelBox = await dialog.boundingBox();
  const footerBox = await dialog.locator('.export-footer').boundingBox();
  expect(panelBox.height).toBeGreaterThan(400);
  expect(panelBox.y + panelBox.height - (footerBox.y + footerBox.height))
    .toBeLessThan(32);
  await display.click();
  await expect(dialog.locator('#output-format')).toHaveText('Display');
  await expect(dialog.locator('#display-content')).toBeVisible();
  await expect(dialog.locator('#result-count-rated')).toHaveText('#1');
  await expect(dialog.locator('#result-content-rated')).toHaveValue('EP1000000A1');
  await expect(dialog.locator('#result-count-seen')).toHaveText('#0');
  await expect(dialog.locator('#result-content-seen')).toHaveValue('');

  // The format chooser and the following content columns share a left edge.
  const formatBox = await dialog.locator('.btn-group[data-name="format"]').boundingBox();
  const ratedBox = await dialog.locator('#display-content .lead.section').first().boundingBox();
  expect(Math.abs(formatBox.x - ratedBox.x)).toBeLessThan(2);

  await share.click();
  await expect(dialog.locator('#display-content')).toBeHidden();
  await expect(dialog.locator('#link-embed-content')).toBeVisible();
  await expect(dialog.locator('#share-link-external'))
    .toHaveValue('https://example.test/shared');
  const internalURL = await dialog.locator('#share-link-numberlist').inputValue();
  expect(new URL(internalURL, page.url()).searchParams.get('numberlist'))
    .toBe('EP1000000A1');

  const firstTickLeft = await dialog.locator('.slider-tick').first()
    .evaluate((element) => parseFloat(element.style.left));
  expect(firstTickLeft).toBeGreaterThanOrEqual(0);

  await page.locator(searchTab).click();
  await expect(dialog).toBeHidden();

  await pasteNumbers(page, 'US1234567A');
  await expect(page.locator('.basket-entry-count')).toHaveText('2');
  await page.locator(exportTab).click();
  await expect(dialog).toBeVisible();
  await display.click();

  await expect(dialog.locator('#result-count-rated')).toHaveText('#2');
  await expect.poll(async () => (
    await dialog.locator('#result-content-rated').inputValue()
  ).split('\n').sort()).toEqual(['EP1000000A1', 'US1234567A']);
});

test('validates output format and ZIP content selection', async ({ page }) => {
  await prepareExport(page);

  const dialog = page.locator('#export-dialog');
  const status = dialog.locator('#export-dialog-status-text');
  const send = dialog.locator('#export-dialog-send-button');
  const zip = dialog.locator('label[for="export-format-zip"]');
  const reports = dialog.locator(
    'input.export-content[name="export-report"]'
  );
  const reportAll = dialog.locator(
    '[data-name="report"] [data-select-all]'
  );

  await send.click();
  await expect(status).toHaveText('Please select output format.');
  await expect(dialog.locator('#export-dialog-spinner')).toBeHidden();

  await zip.click();
  await expect(dialog.locator('#output-format')).toHaveText('ZIP');
  await expect(zip).toHaveCSS('background-color', 'rgb(23, 162, 184)');
  await expect(dialog.locator('#zip-content')).toBeVisible();
  await send.click();
  await expect(status).toHaveText('Please choose any report or media format.');

  await reportAll.click();
  await expect(reports).toHaveCount(5);
  await expect(dialog.locator(
    'input.export-content[name="export-report"]:checked'
  )).toHaveCount(5);
  await expect(
    dialog.locator('label[for="export-report-xlsx"]')
  ).toHaveCSS('background-color', 'rgb(23, 162, 184)');
  await expect(dialog.locator('#report-parts'))
    .toHaveText('Workbook, Text report, PDF report, CSV, JSON');

  await reportAll.click();
  await expect(dialog.locator(
    'input.export-content[name="export-report"]:checked'
  )).toHaveCount(0);
  await expect(dialog.locator('#report-parts')).toHaveText('');
});
