const { test, expect } = require('@playwright/test');

test.use({ storageState: { cookies: [], origins: [] } });

const chooserName = '#project-chooser-name';
const projectList = '#project-chooser-list';
const actionsToggle = '#project-actions > button';
const editor = '#project-name-editor .editable-container';
const basketEditor = '#basket-editor-dialog';

async function waitForActiveProject(page, name) {

  // The chooser renders before the basket has finished loading.
  await page.waitForFunction((expectedName) => {
    const app = window.navigatorApp;
    return Boolean(
      app?.project &&
        app.project.get('name') === expectedName &&
        app.options.config.get('project') === expectedName
    );
  }, name);

  await expect(page.locator(chooserName)).toHaveText(name);
  await expect(page.locator('#basket-editor-button')).toBeVisible();
}

async function openNavigator(page) {
  const response = await page.goto('/navigator/');
  expect(response?.ok()).toBe(true);
  await expect(page.locator('#basket-editor-button')).toBeVisible();
}

async function openBasketEditor(page) {
  const dialog = page.locator(basketEditor);
  if (!(await dialog.isVisible())) {
    await page.locator('#basket-editor-button').click();
  }
  await expect(dialog).toBeVisible();
}

async function closeBasketEditor(page) {
  const dialog = page.locator(basketEditor);
  if (await dialog.isVisible()) {
    // Bootstrap focuses the dialog when its opening transition completes.
    await expect(dialog).toBeFocused();
    await dialog.locator('.modal-footer .btn').click();
    await expect(dialog).toBeHidden();
    await expect(page.locator('.modal-backdrop')).toHaveCount(0);
  }
}

async function createProject(page, name) {
  await page.locator(actionsToggle).click();
  await page.locator('#project-create-button').click();
  await expect(page.locator(editor)).toBeVisible();
  await page.locator(`${editor} .editable-input input`).fill(name);
  await page.locator(`${editor} .editable-submit`).click();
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

async function pasteNumbers(page, text) {
  await openBasketEditor(page);

  // Dispatch a paste event with clipboard data. The application handles the
  // event and performs its normal asynchronous saves and rerenders.
  await page.locator('#basket').evaluate((element, clipboardText) => {
    const clipboardData = new DataTransfer();
    clipboardData.setData('text/plain', clipboardText);
    element.dispatchEvent(
      new ClipboardEvent('paste', {
        bubbles: true,
        cancelable: true,
        clipboardData,
      })
    );
  }, text);
}

async function expectBasket(page, numbers) {
  await expect(page.locator('.basket-entry-count')).toHaveText(
    String(numbers.length)
  );
  await expect(page.locator('.basket-seen-count')).toHaveText('0');

  await openBasketEditor(page);

  // The application pads each displayed number and may append rating marks.
  await expect
    .poll(async () => {
      const value = await page.locator('#basket').inputValue();
      return value
        .split('\n')
        .map((line) => line.trim().split(/\s+/)[0])
        .filter(Boolean)
        .sort();
    })
    .toEqual([...numbers].sort());

  await closeBasketEditor(page);
}

test.beforeEach(async ({ page }) => {
  await openNavigator(page);
});

test('shows the project hierarchy and opens the basket editor', async ({ page }) => {
  const organization = await page.evaluate(() =>
    window.navigatorApp.options.config.get('context')
  );
  await expect(page.locator('#project-organization')).toHaveText(organization);

  // The project chooser sits above the query builder, and the basket controls
  // are part of the same toolbar, right-aligned before the project actions.
  await expect(page.locator('#basket-form')).toHaveCount(0);
  await expect(page.locator('.basket-actions .basket-status')).toHaveCount(1);
  const projectBox = await page.locator('#project-chooser-area').boundingBox();
  const queryBox = await page.locator('#querybuilder-region').boundingBox();
  const reviewBox = await page.locator('#basket-review-button').boundingBox();
  const exportBox = await page.locator('#dossier-export-button').boundingBox();
  const projectActionsBox = await page.locator('#project-actions').boundingBox();
  expect(projectBox.y + projectBox.height).toBeLessThanOrEqual(queryBox.y);
  expect(reviewBox.x).toBeGreaterThanOrEqual(
    projectBox.x + projectBox.width
  );
  expect(projectActionsBox.x).toBeGreaterThanOrEqual(
    exportBox.x + exportBox.width
  );

  // Changing the project name length must not move the right-aligned controls.
  const longName = 'Project with a much longer name';
  await page.evaluate((name) => {
    window.navigatorApp.project.save({ name });
  }, longName);
  await expect(page.locator(chooserName)).toHaveText(longName);
  const reviewBoxAfter = await page
    .locator('#basket-review-button')
    .boundingBox();
  expect(reviewBoxAfter.x).toBeCloseTo(reviewBox.x, 1);

  await expect(page.locator(basketEditor)).toBeHidden();
  await expect(page.locator('#basket')).toBeHidden();

  await openBasketEditor(page);
  await expect(page.locator('#basket')).toBeVisible();
  await expect(page.locator('#basket-editor-title')).toHaveText(
    await page.locator(chooserName).textContent()
  );
  const originalButton = await page.locator('#basket-editor-button').elementHandle();
  await page.evaluate(() => window.navigatorApp.basketView.render());
  expect(await originalButton.evaluate((button) => button.isConnected)).toBe(false);
  await closeBasketEditor(page);
  await expect(page.locator('#basket-editor-button')).toBeFocused();
});

test('cleans up the basket editor when its view is destroyed during opening', async ({ page }) => {
  await page.evaluate(() => {
    const view = window.navigatorApp.basketView;
    view.open_editor();
    view.destroy();
  });

  await expect(page.locator(basketEditor)).toHaveCount(0);
  await expect(page.locator('.modal-backdrop')).toHaveCount(0);
  await expect(page.locator('body')).not.toHaveClass(/modal-open/);
});

test('ships the basket with a configured submit field or the default payload field', async ({ page }) => {
  await pasteNumbers(page, 'EP1000000A1');
  await expectBasket(page, ['EP1000000A1']);
  await page.route('**/basket-ship-test', (route) => route.fulfill({ status: 200 }));

  for (const [configuredName, expectedName] of [['submit', 'submit'], ['', 'payload']]) {
    const [request] = await Promise.all([
      page.waitForRequest((request) =>
        request.url().endsWith('/basket-ship-test') && request.method() === 'POST'
      ),
      page.evaluate((fieldName) => {
        const app = window.navigatorApp;
        if (!document.querySelector('iframe[name="basket-ship-test"]')) {
          const frame = document.createElement('iframe');
          frame.name = 'basket-ship-test';
          frame.hidden = true;
          document.body.append(frame);
        }
        app.options.config.set({
          'ship-url': '/basket-ship-test',
          'ship-frame': 'basket-ship-test',
          'ship-param': fieldName,
        });
        app.basketView.submit_to_ship();
      }, configuredName),
    ]);
    expect([...new URLSearchParams(request.postData())]).toEqual([[expectedName, 'EP1000000A1']]);
    await expect(page.locator('form[action="/basket-ship-test"]')).toHaveCount(0);
  }
});

test('styles basket controls and keeps counter popovers working', async ({ page }) => {
  await expect(page.locator('#basket-review-button i'))
    .toHaveClass(/glyphicon-arrow-down/);

  // When the Submit button is hidden, Editor is the first visible command and
  // must retain its rounded left edge.
  const editorRadius = await page
    .locator('#basket-editor-button')
    .evaluate((element) => parseFloat(getComputedStyle(element).borderTopLeftRadius));
  expect(editorRadius).toBeGreaterThan(0);

  await page.locator('#basket-entry-count-button').hover();
  const popover = page.locator('.popover.show');
  await expect(popover).toBeVisible();
  await expect(popover).toContainText('Number of rated documents');
});

test('warns when an empty basket is reviewed', async ({ page }) => {
  await expectBasket(page, []);
  await page.locator('#basket-review-button').click();

  const label = page.locator('md-gb-snackbar [part="label"]');
  await expect(label).toBeVisible();
  await expect(label).toHaveText(
    "An empty collection can't be reviewed, please add some documents."
  );
  await expectBasket(page, []);
});

test('imports pasted numbers and restores them after reload', async ({ page }) => {
  await createProject(page, 'Paste test');
  await expectBasket(page, []);

  await pasteNumbers(page, 'EP1000000A1\nUS1234567A');
  await expectBasket(page, ['EP1000000A1', 'US1234567A']);

  // Select the project again after navigation to check persisted content.
  await openNavigator(page);
  await switchProject(page, 'Paste test');
  await expectBasket(page, ['EP1000000A1', 'US1234567A']);
});

test('keeps basket content separate between projects', async ({ page }) => {
  await createProject(page, 'Alpha');
  await pasteNumbers(page, 'EP1000000A1');
  await expectBasket(page, ['EP1000000A1']);

  await createProject(page, 'Beta');
  await expectBasket(page, []);
  await pasteNumbers(page, 'US1234567A');
  await expectBasket(page, ['US1234567A']);

  await switchProject(page, 'Alpha');
  await expectBasket(page, ['EP1000000A1']);

  await switchProject(page, 'Beta');
  await expectBasket(page, ['US1234567A']);

  await openNavigator(page);
  await switchProject(page, 'Alpha');
  await expectBasket(page, ['EP1000000A1']);
  await switchProject(page, 'Beta');
  await expectBasket(page, ['US1234567A']);
});

test('rates a document without using an undefined storage key', async ({ page }) => {
  const warnings = [];
  page.on('console', (message) => {
    if (
      message.type() === 'warning' &&
      message.text().includes('used as a key, but it is not a string')
    ) {
      warnings.push(message.text());
    }
  });

  await createProject(page, 'Rating test');
  await pasteNumbers(page, 'EP1000000A1');
  await expectBasket(page, ['EP1000000A1']);

  await page.evaluate(() => {
    window.navigatorApp.document_rate('EP1000000A1', 3, false);
  });

  await expect.poll(async () => page.evaluate(() => {
    const entry = window.navigatorApp.basketModel.get_entry_by_number(
      'EP1000000A1'
    );
    return entry && entry.get('score');
  })).toBe(3);

  expect(warnings).toEqual([]);
});
