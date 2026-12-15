// (c) 2014-2026 Andreas Motl <andreas.motl@ip-tools.org>
const { test, expect } = require('../coverage.fixture');

test.use({ storageState: { cookies: [], origins: [] } });

const chooserName = '#project-chooser-name';
const projectList = '#project-chooser-list';
const editor = '#project-name-editor .editable-container';
const basketEditor = '#basket-editor';
const basketInput = '#basket-editor-input';
const basketItems = '.basket-editor-item';
const editTab = '#project-workspace-tab-edit';
const searchTab = '#project-workspace-tab-search';
const reviewTab = '#project-workspace-tab-review';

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
}

async function openNavigator(page) {
  const response = await page.goto('/navigator/');
  expect(response?.ok()).toBe(true);
  await expect(page.locator('#querybuilder-area')).toBeVisible();
}

async function openBasketEditor(page) {
  await page.locator(editTab).click();
  await expect(page.locator('#project-workspace-pane-edit')).toBeVisible();
  await expect(page.locator(basketEditor)).toBeVisible();
}

async function closeBasketEditor(page) {
  if (await page.locator('#project-workspace-pane-edit').isVisible()) {
    await page.locator(searchTab).click();
    await expect(page.locator('#project-workspace-pane-edit')).toBeHidden();
  }
}

async function createProject(page, name) {
  await page.locator('#menu-region .menu-opener').click();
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
  await page.locator(basketInput).evaluate((element, clipboardText) => {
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

  await expect(page.locator(basketItems)).toHaveCount(numbers.length);
  await expect(page.locator('.basket-editor-entry-count')).toHaveText(
    numbers.length === 1 ? '1 document' : `${numbers.length} documents`
  );
  await expect
    .poll(async () => (
      await page.locator('.basket-editor-item-number').allTextContents()
    ).map((number) => number.trim()).sort())
    .toEqual([...numbers].sort());

  await closeBasketEditor(page);
}

test.beforeEach(async ({ page }) => {
  await openNavigator(page);
});

test('shows the project hierarchy and organizes the workspace into tabs', async ({ page }) => {
  const organization = await page.evaluate(() =>
    window.navigatorApp.options.config.get('context')
  );
  await expect(page.locator('#project-organization')).toHaveText(organization);

  // The project chooser sits in the header above the query builder.
  const projectBox = await page.locator('#project-chooser-area').boundingBox();
  const queryBox = await page.locator('#querybuilder-region').boundingBox();
  expect(projectBox.y + projectBox.height).toBeLessThanOrEqual(queryBox.y);

  // The workspace exposes the search, collection, export, and settings panes.
  const tabs = page.locator('[data-workspace-tab]');
  for (const [index, label] of ['Search', 'Edit', 'Review', 'Export', 'Keywords', 'Settings'].entries()) {
    await expect(tabs.nth(index)).toContainText(label);
  }
  await expect(page.locator('#project-workspace-tab-search')).toHaveAttribute('aria-selected', 'true');
  await expect(page.locator('#project-workspace-pane-search')).toBeVisible();
  await expect(page.locator(basketEditor)).toBeHidden();

  await openBasketEditor(page);
  await expect(page.locator(basketInput)).toBeVisible();
  const projectName = await page.locator(chooserName).textContent();
  await expect(page.locator('#basket-editor-label')).toHaveText('Edit collection');
  await expect(page.locator('#basket-editor-label')).not.toContainText(projectName);

  // Rerendering the basket controls must not discard the editor panel.
  const originalEditor = await page.locator(basketEditor).elementHandle();
  await page.evaluate(() => window.navigatorApp.basketView.render());
  expect(await originalEditor.evaluate((element) => element.isConnected)).toBe(true);

  await closeBasketEditor(page);
});

test('cleans up the basket editor when its view is destroyed', async ({ page }) => {
  await openBasketEditor(page);
  await page.evaluate(() => window.navigatorApp.basketView.destroy());
  await expect(page.locator(basketEditor)).toHaveCount(0);
});

test('removes single documents and clears the collection', async ({ page }) => {
  await createProject(page, 'Editor actions');
  await openBasketEditor(page);

  // Add numbers through the form and via pasted lists.
  await page.locator(basketInput).fill('EP1000000A1');
  await page.locator(basketInput).press('Enter');
  await expect(page.locator('.basket-entry-count')).toHaveText('1');

  await page.locator(basketInput).fill('US1234567A');
  await page.locator('#basket-editor-add-button').click();
  await expect(page.locator('.basket-entry-count')).toHaveText('2');

  // Newest entries appear first.
  await expect(page.locator('.basket-editor-item-number')).toHaveText(
    ['US1234567A', 'EP1000000A1']
  );
  await expectBasket(page, ['EP1000000A1', 'US1234567A']);

  await openBasketEditor(page);
  await page.context().grantPermissions(['clipboard-read', 'clipboard-write']);
  await page.locator(
    '.basket-editor-item[data-document-number="US1234567A"] .basket-editor-item-copy'
  ).click();
  await expect.poll(() => page.evaluate(() => navigator.clipboard.readText()))
    .toBe('US1234567A');

  await page.locator(
    '.basket-editor-item-remove[data-document-number="EP1000000A1"]'
  ).click();
  await expect(page.locator('.basket-entry-count')).toHaveText('1');
  await expect(page.locator(basketItems)).toHaveCount(1);
  await expect(page.locator('.basket-editor-item-number')).toHaveText(
    'US1234567A'
  );

  await page.evaluate(() => {
    const model = window.navigatorApp.basketModel;
    const original = model.fetch_entries;
    window.__fetchEntriesCalls = 0;
    model.fetch_entries = function() {
      window.__fetchEntriesCalls += 1;
      return original.apply(this, arguments);
    };
    const originalClear = model.clear;
    window.__clearPromise = null;
    model.clear = function() {
      window.__clearPromise = originalClear.apply(this, arguments);
      return window.__clearPromise;
    };
  });

  await page.locator('#basket-editor-clear-button').click();
  const dialog = page.locator('md-dialog');
  await expect(dialog).toContainText('Remove all documents from the collection?');
  await dialog.locator('[value="confirm"]').click();

  await page.evaluate(() => window.__clearPromise);
  await expect(page.locator('.basket-entry-count')).toHaveText('0');
  await expect(page.locator(basketItems)).toHaveCount(0);
  await expect(page.locator('#basket-editor-empty')).toBeVisible();
  await expect(page.locator('#basket-editor-clear-button')).toBeDisabled();
  await expect.poll(() => page.evaluate(() => window.__fetchEntriesCalls))
    .toBe(0);
});

test('escapes document numbers in the collection editor', async ({ page }) => {
  await createProject(page, 'Escape test');
  await openBasketEditor(page);

  const number = '<img src=x onerror="window.__xss=1">';
  await page.locator(basketInput).fill(number);
  await page.locator(basketInput).press('Enter');

  await expect(page.locator(basketItems)).toHaveCount(1);
  await expect(page.locator('.basket-editor-item-number')).toHaveText(number);
  expect(await page.evaluate(() => window.__xss)).toBeUndefined();
});

test('handles editor edge cases and review action', async ({ page }) => {
  await createProject(page, 'Editor edge cases');
  await openBasketEditor(page);

  // Empty submissions are ignored.
  await page.locator('#basket-editor-add-button').click();
  await expect(page.locator(basketItems)).toHaveCount(0);

  // Exercise the rating controller action callback.
  await page.evaluate(() => {
    const widget = document.createElement('span');
    widget.id = 'test-rating-widget';
    widget.className = 'rating-widget';
    widget.dataset.documentNumber = 'EP1000000A1';
    document.body.append(widget);
    window.__ratingAction = undefined;
    window.navigatorApp.rating.setup_ui({
      callback: (number, score, dismiss) => {
        window.__ratingAction = {number, score, dismiss};
      },
    });
  });
  await page.locator('#test-rating-widget img[alt="3"]').click();
  await expect.poll(() => page.evaluate(() => {
    const action = window.__ratingAction;
    return action && {
      number: action.number,
      score: Number(action.score),
      dismiss: action.dismiss,
    };
  })).toEqual({
    number: 'EP1000000A1',
    score: 3,
    dismiss: false,
  });
  await page.evaluate(() => document.querySelector('#test-rating-widget')?.remove());

  // A row rating uses the shared document_rate path.
  await page.locator(basketInput).fill('EP1000000A1');
  await page.locator(basketInput).press('Enter');
  await expect(page.locator(basketItems)).toHaveCount(1);
  await page.locator('.basket-editor-item-rating img[alt="3"]').click();
  await expect.poll(() => page.evaluate(() => Number(
    window.navigatorApp.basketModel.get_entry_by_number('EP1000000A1')?.get('score')
  ))).toBe(3);

  // Completing a partially typed number leaves pasted text to the browser.
  const pasteState = await page.evaluate(() => {
    const view = window.navigatorApp.basketView.editorView;
    const input = document.querySelector('#basket-editor-input');
    let prevented = false;
    input.value = 'EP';
    view.on_paste({
      delegateTarget: input,
      preventDefault: () => { prevented = true; },
    });
    const value = input.value;
    input.value = '';
    return {prevented, value};
  });
  expect(pasteState).toEqual({prevented: false, value: 'EP'});

  // The editor Review button activates the review workspace.
  await page.evaluate(() => {
    window.__reviewCalled = false;
    window.navigatorApp.basketModel.review = () => {
      window.__reviewCalled = true;
    };
  });
  await page.locator('#basket-editor-review-button').click();
  await expect(page.locator('#project-workspace-tab-review')).toHaveClass(/active/);
  expect(await page.evaluate(() => window.__reviewCalled)).toBe(true);

  await page.locator('#project-workspace-tab-edit').click();
  await page.evaluate(() => {
    const view = window.navigatorApp.basketView.editorView;
    view.scroll_to_entry('MISSING');
    view.scroll_to_entry('EP1000000A1');

    const element = view.el;
    view.el = null;
    view.update_summary();
    view.el = element;
  });
  await expect(page.locator('.basket-editor-item')).toHaveClass(
    /basket-editor-item-highlight/
  );
  await expect.poll(async () => page.locator('.basket-editor-item')
    .evaluate((element) => element.classList.contains('basket-editor-item-highlight')),
    {timeout: 3000}
  ).toBe(false);
});

test('covers collection model edge cases', async ({ page }) => {
  await createProject(page, 'Model edge cases');
  await openBasketEditor(page);
  await page.locator(basketInput).fill('EP1000000A1');
  await page.locator(basketInput).press('Enter');
  await expect(page.locator(basketItems)).toHaveCount(1);

  const state = await page.evaluate(async () => {
    const model = window.navigatorApp.basketModel;
    const localforage = window.Backbone.localforage.localforageInstance;
    const basketKey = model.sync.localforageKey;
    const setItem = localforage.setItem;
    const getItem = localforage.getItem;
    const removeItem = localforage.removeItem;

    const existing = model.get_entry_by_number('EP1000000A1');
    const previousSeen = existing.get('seen');
    const existingEntryKey = model.entry_storage_key(existing);
    localforage.setItem = function(key) {
      if (key === existingEntryKey) {
        return Promise.reject(new Error('forced seen failure'));
      }
      return setItem.apply(localforage, arguments);
    };
    const resetSeenError = await model.add('EP1000000A1', {
      reset_seen: true,
    }).then(() => 'resolved', () => 'rejected');
    localforage.setItem = setItem;
    const seenRestored = existing.get('seen') === previousSeen;

    const resetSeenExisting = await model.add('EP1000000A1', {
      reset_seen: true,
    }).then(() => 'resolved', () => 'rejected');

    const missingRemove = await model.remove('MISSING').then(
      () => 'resolved', () => 'rejected'
    );

    const removedId = model.get_entry_by_number('EP1000000A1').id;
    localforage.setItem = function(key) {
      if (key === basketKey) {
        return Promise.reject(new Error('forced save failure'));
      }
      return setItem.apply(localforage, arguments);
    };
    const removeError = await model.remove('EP1000000A1').then(
      () => 'resolved', () => 'rejected'
    );
    localforage.setItem = setItem;
    const entriesAfterRemoveError = model.get('entries').length;
    const storedAfterRemoveError = (
      await getItem.call(localforage, basketKey)
    ).entries;

    const removedAfterError = await model.remove('EP1000000A1').then(
      () => 'resolved', () => 'rejected'
    );
    const emptyClear = await model.clear().then(
      () => 'resolved', () => 'rejected'
    );

    await model.add('US1234567A', {reset_seen: true});
    const clearId = model.get_entry_by_number('US1234567A').id;
    localforage.setItem = function(key) {
      if (key === basketKey) {
        return Promise.reject(new Error('forced storage failure'));
      }
      return setItem.apply(localforage, arguments);
    };
    const clearError = await model.clear().then(
      () => 'resolved', () => 'rejected'
    );
    localforage.setItem = setItem;
    const entriesAfterClearError = model.get('entries').length;
    const storedAfterClearError = (
      await getItem.call(localforage, basketKey)
    ).entries;

    localforage.removeItem = function() {
      return Promise.reject(new Error('forced removal failure'));
    };
    const removalErrorClear = await model.clear().then(
      () => 'resolved', () => 'rejected'
    );
    localforage.removeItem = removeItem;
    const entriesAfterRemovalFailure = model.get('entries').length;

    localforage.setItem = function(key) {
      if (key === basketKey) {
        return Promise.reject(new Error('forced add failure'));
      }
      return setItem.apply(localforage, arguments);
    };
    const addError = await model.add('US1234567A').then(
      () => 'resolved', () => 'rejected'
    );
    localforage.setItem = setItem;
    const entriesAfterAddError = model.get('entries').length;

    // If the entry cleanup also fails, the add still rejects cleanly.
    localforage.setItem = function(key) {
      if (key === basketKey) {
        return Promise.reject(new Error('forced cleanup add failure'));
      }
      return setItem.apply(localforage, arguments);
    };
    localforage.removeItem = function() {
      return Promise.reject(new Error('forced cleanup failure'));
    };
    const addCleanupError = await model.add('EP1000000A1').then(
      () => 'resolved', () => 'rejected'
    );
    localforage.setItem = setItem;
    localforage.removeItem = removeItem;
    const entriesAfterAddCleanupError = model.get('entries').length;

    // A retry after storage recovers must commit the basket reference.
    const retried = await model.add('US1234567A').then(
      (entry) => entry, () => null
    );
    const storedAfterRetry = (
      await getItem.call(localforage, basketKey)
    ).entries;
    const liveAfterRetry = model.get('entries').map(
      (entry) => entry.get('number')
    );
    await model.remove('US1234567A');

    // The basket commit wins even when entry-record cleanup fails.
    await model.add('EP1000000A1');
    localforage.removeItem = function() {
      return Promise.reject(new Error('forced remove cleanup failure'));
    };
    const removeCleanupError = await model.remove('EP1000000A1').then(
      () => 'resolved', () => 'rejected'
    );
    localforage.removeItem = removeItem;
    const entriesAfterRemoveCleanupError = model.get('entries').length;
    const storedAfterRemoveCleanupError = (
      await getItem.call(localforage, basketKey)
    ).entries;

    localforage.setItem = function(key) {
      if (key === basketKey) {
        return Promise.reject(new Error('forced batch failure'));
      }
      return setItem.apply(localforage, arguments);
    };
    const addMultiError = await model.add_multi([
      'DE1000000A1', 'WO2024012345A1',
    ]).then(() => 'resolved', () => 'rejected');
    localforage.setItem = setItem;
    const entriesAfterAddMultiError = model.get('entries').length;

    const originalFetchRelated = model.fetchRelated;
    model.fetchRelated = function() {
      return Promise.reject(new Error('forced refresh failure'));
    };
    const refreshError = await model.refresh().then(
      () => 'resolved', () => 'rejected'
    );
    model.fetchRelated = originalFetchRelated;

    // A failed entry read with a successful repair write refreshes.
    const repairEntry = await model.add('EP1000000A1');
    const repairKey = model.entry_storage_key(repairEntry);
    localforage.getItem = function(key, callback) {
      if (key === repairKey) {
        if (callback) {
          callback(new Error('forced read failure'));
          return;
        }
        return Promise.reject(new Error('forced read failure'));
      }
      return getItem.apply(localforage, arguments);
    };
    const repairSuccess = await model.refresh().then(
      () => 'resolved', () => 'rejected'
    );
    localforage.getItem = getItem;

    // A failed entry read plus failed repair write rejects the refresh.
    localforage.getItem = function(key, callback) {
      if (key === repairKey) {
        if (callback) {
          callback(new Error('forced read failure'));
          return;
        }
        return Promise.reject(new Error('forced read failure'));
      }
      return getItem.apply(localforage, arguments);
    };
    localforage.setItem = function(key) {
      if (key === repairKey) {
        return Promise.reject(new Error('forced repair failure'));
      }
      return setItem.apply(localforage, arguments);
    };
    const repairError = await model.refresh().then(
      () => 'resolved', () => 'rejected'
    );
    localforage.getItem = getItem;
    localforage.setItem = setItem;
    await model.remove('EP1000000A1');

    const view = window.navigatorApp.basketView;
    const get = view.model.get;
    view.dispose_editor();
    view.model.get = function(attribute) {
      if (attribute === 'entries') {
        return null;
      }
      return get.apply(this, arguments);
    };
    view.setup_editor();
    view.model.get = get;
    view.setup_editor();

    return {
      resetSeenError,
      seenRestored,
      resetSeenExisting,
      missingRemove,
      removeError,
      entriesAfterRemoveError,
      removedId,
      storedAfterRemoveError,
      removedAfterError,
      emptyClear,
      clearError,
      clearId,
      entriesAfterClearError,
      storedAfterClearError,
      removalErrorClear,
      entriesAfterRemovalFailure,
      addError,
      entriesAfterAddError,
      addCleanupError,
      entriesAfterAddCleanupError,
      retryId: retried && retried.id,
      storedAfterRetry,
      liveAfterRetry,
      removeCleanupError,
      entriesAfterRemoveCleanupError,
      storedAfterRemoveCleanupError,
      addMultiError,
      entriesAfterAddMultiError,
      refreshError,
      repairSuccess,
      repairError,
    };
  });

  expect(state).toMatchObject({
    resetSeenError: 'rejected',
    seenRestored: true,
    resetSeenExisting: 'resolved',
    missingRemove: 'resolved',
    removeError: 'rejected',
    entriesAfterRemoveError: 1,
    removedAfterError: 'resolved',
    emptyClear: 'resolved',
    clearError: 'rejected',
    entriesAfterClearError: 1,
    removalErrorClear: 'resolved',
    entriesAfterRemovalFailure: 0,
    addError: 'rejected',
    entriesAfterAddError: 0,
    addCleanupError: 'rejected',
    entriesAfterAddCleanupError: 0,
    liveAfterRetry: ['US1234567A'],
    removeCleanupError: 'resolved',
    entriesAfterRemoveCleanupError: 0,
    storedAfterRemoveCleanupError: [],
    addMultiError: 'rejected',
    entriesAfterAddMultiError: 0,
    refreshError: 'rejected',
    repairSuccess: 'resolved',
    repairError: 'rejected',
  });
  expect(state.storedAfterRemoveError).toEqual([state.removedId]);
  expect(state.storedAfterClearError).toEqual([state.clearId]);
  expect(state.retryId).toEqual(expect.any(String));
  expect(state.storedAfterRetry).toEqual([state.retryId]);
});

test('serializes overlapping add and clear writes', async ({ page }) => {
  await createProject(page, 'Write race');
  await page.evaluate(() => window.navigatorApp.basketModel.add('EP1000000A1'));

  const result = await page.evaluate(async () => {
    const model = window.navigatorApp.basketModel;
    const localforage = window.Backbone.localforage.localforageInstance;
    const basketKey = model.sync.localforageKey;
    const originalSetItem = localforage.setItem;
    const originalGetItem = localforage.getItem;
    const clearedId = model.get_entry_by_number('EP1000000A1').id;

    let release;
    const gate = new Promise((resolve) => { release = resolve; });
    let delayedResolve;
    const delayedStarted = new Promise((resolve) => { delayedResolve = resolve; });
    let delayed = false;
    localforage.setItem = function(key, value, callback) {
      if (!delayed && key === basketKey) {
        delayed = true;
        delayedResolve();
        return gate.then(() => originalSetItem.call(localforage, key, value, callback));
      }
      return originalSetItem.call(localforage, key, value, callback);
    };

    const cleared = model.clear();
    await delayedStarted;

    const added = model.add('US1234567A');
    let addSettled = false;
    added.then(() => { addSettled = true; }, () => { addSettled = true; });
    await new Promise((resolve) => setTimeout(resolve, 25));

    const addPendingBeforeRelease = !addSettled;
    const liveBeforeRelease = model.get('entries').map((entry) => entry.get('number'));

    release();
    await Promise.all([cleared, added]);
    localforage.setItem = originalSetItem;

    const stored = await originalGetItem.call(localforage, basketKey);
    return {
      stored: stored.entries,
      live: model.get('entries').map((entry) => entry.get('number')),
      clearedId,
      addedId: model.get_entry_by_number('US1234567A').id,
      addPendingBeforeRelease,
      liveBeforeRelease,
    };
  });

  expect(result.addPendingBeforeRelease).toBe(true);
  expect(result.liveBeforeRelease).toEqual(['EP1000000A1']);
  expect(result.stored).not.toContain(result.clearedId);
  expect(result.stored).toContain(result.addedId);
  expect(result.live).toEqual(['US1234567A']);
});

test('waits for clear before adding existing or removing entries', async ({ page }) => {
  await createProject(page, 'Clear ordering');
  await page.evaluate(async () => {
    const model = window.navigatorApp.basketModel;
    await model.add('EP1000000A1');
    await model.add('US1234567A');
  });

  const result = await page.evaluate(async () => {
    const model = window.navigatorApp.basketModel;
    const localforage = window.Backbone.localforage.localforageInstance;
    const basketKey = model.sync.localforageKey;
    const originalSetItem = localforage.setItem;
    const originalGetItem = localforage.getItem;
    const clearedId = model.get_entry_by_number('EP1000000A1').id;
    const removedId = model.get_entry_by_number('US1234567A').id;

    let release;
    const gate = new Promise((resolve) => { release = resolve; });
    let delayedResolve;
    const delayedStarted = new Promise((resolve) => { delayedResolve = resolve; });
    let delayed = false;
    localforage.setItem = function(key, value, callback) {
      if (!delayed && key === basketKey) {
        delayed = true;
        delayedResolve();
        return gate.then(() => originalSetItem.call(localforage, key, value, callback));
      }
      return originalSetItem.call(localforage, key, value, callback);
    };

    const cleared = model.clear();
    await delayedStarted;

    const existing = model.add('EP1000000A1');
    const removed = model.remove('US1234567A');
    let existingSettled = false;
    let removedSettled = false;
    existing.then(() => { existingSettled = true; }, () => { existingSettled = true; });
    removed.then(() => { removedSettled = true; }, () => { removedSettled = true; });
    await new Promise((resolve) => setTimeout(resolve, 25));

    const bothPendingBeforeRelease = !existingSettled && !removedSettled;
    release();
    await Promise.all([cleared, existing, removed]);
    localforage.setItem = originalSetItem;

    const stored = await originalGetItem.call(localforage, basketKey);
    return {
      stored: stored.entries,
      live: model.get('entries').map((entry) => entry.get('number')),
      clearedId,
      removedId,
      addedId: model.get_entry_by_number('EP1000000A1').id,
      bothPendingBeforeRelease,
    };
  });

  expect(result.bothPendingBeforeRelease).toBe(true);
  expect(result.stored).not.toContain(result.clearedId);
  expect(result.stored).not.toContain(result.removedId);
  expect(result.stored).toEqual([result.addedId]);
  expect(result.live).toEqual(['EP1000000A1']);
});

test('orders clear after an add that already started', async ({ page }) => {
  await createProject(page, 'Started add');

  const result = await page.evaluate(async () => {
    const model = window.navigatorApp.basketModel;
    const localforage = window.Backbone.localforage.localforageInstance;
    const basketKey = model.sync.localforageKey;
    const originalSetItem = localforage.setItem;
    const originalGetItem = localforage.getItem;

    let release;
    const gate = new Promise((resolve) => { release = resolve; });
    let startedResolve;
    const started = new Promise((resolve) => { startedResolve = resolve; });
    let delayed = false;
    localforage.setItem = function(key, value, callback) {
      if (!delayed && String(key).startsWith('BasketEntry/')) {
        delayed = true;
        startedResolve();
        return gate.then(() => originalSetItem.call(localforage, key, value, callback));
      }
      return originalSetItem.call(localforage, key, value, callback);
    };

    const added = model.add('EP1000000A1');
    await started;
    const cleared = model.clear();

    let addSettled = false;
    let clearSettled = false;
    added.then(() => { addSettled = true; }, () => { addSettled = true; });
    cleared.then(() => { clearSettled = true; }, () => { clearSettled = true; });
    await new Promise((resolve) => setTimeout(resolve, 25));

    const addPendingBeforeRelease = !addSettled;
    const clearPendingBeforeRelease = !clearSettled;
    release();
    const outcomes = await Promise.all([
      added.then(() => 'resolved', () => 'rejected'),
      cleared.then(() => 'resolved', () => 'rejected'),
    ]);
    localforage.setItem = originalSetItem;

    const stored = await originalGetItem.call(localforage, basketKey);
    return {
      addPendingBeforeRelease,
      clearPendingBeforeRelease,
      outcomes,
      stored: stored.entries,
      live: model.get('entries').map((entry) => entry.get('number')),
    };
  });

  expect(result.addPendingBeforeRelease).toBe(true);
  expect(result.clearPendingBeforeRelease).toBe(true);
  expect(result.outcomes).toEqual(['resolved', 'resolved']);
  expect(result.stored).toEqual([]);
  expect(result.live).toEqual([]);
});

test('serializes repeated clear requests', async ({ page }) => {
  await createProject(page, 'Repeated clear');
  await page.evaluate(() => window.navigatorApp.basketModel.add('US1234567A'));

  const result = await page.evaluate(async () => {
    const model = window.navigatorApp.basketModel;
    const localforage = window.Backbone.localforage.localforageInstance;
    const basketKey = model.sync.localforageKey;
    const originalSetItem = localforage.setItem;
    const originalGetItem = localforage.getItem;

    let release;
    const gate = new Promise((resolve) => { release = resolve; });
    let startedResolve;
    const started = new Promise((resolve) => { startedResolve = resolve; });
    let delayed = false;
    localforage.setItem = function(key, value, callback) {
      if (!delayed && key === basketKey) {
        delayed = true;
        startedResolve();
        return gate.then(() => originalSetItem.call(localforage, key, value, callback));
      }
      return originalSetItem.call(localforage, key, value, callback);
    };

    const first = model.clear();
    await started;
    const second = model.clear();

    let firstSettled = false;
    let secondSettled = false;
    first.then(() => { firstSettled = true; }, () => { firstSettled = true; });
    second.then(() => { secondSettled = true; }, () => { secondSettled = true; });
    await new Promise((resolve) => setTimeout(resolve, 25));

    const bothPendingBeforeRelease = !firstSettled && !secondSettled;
    release();
    const outcomes = await Promise.all([
      first.then(() => 'resolved', () => 'rejected'),
      second.then(() => 'resolved', () => 'rejected'),
    ]);
    localforage.setItem = originalSetItem;

    const stored = await originalGetItem.call(localforage, basketKey);
    return {
      bothPendingBeforeRelease,
      outcomes,
      stored: stored.entries,
      live: model.get('entries').map((entry) => entry.get('number')),
    };
  });

  expect(result.bothPendingBeforeRelease).toBe(true);
  expect(result.outcomes).toEqual(['resolved', 'resolved']);
  expect(result.stored).toEqual([]);
  expect(result.live).toEqual([]);
});

test('settles add_multi after refreshing the collection', async ({ page }) => {
  await createProject(page, 'Batch refresh');

  const result = await page.evaluate(async () => {
    const model = window.navigatorApp.basketModel;
    const localforage = window.Backbone.localforage.localforageInstance;
    const originalGetItem = localforage.getItem;

    let release;
    const gate = new Promise((resolve) => { release = resolve; });
    let startedResolve;
    const started = new Promise((resolve) => { startedResolve = resolve; });
    let delayed = false;
    localforage.getItem = function(key, callback) {
      if (!delayed && String(key).startsWith('BasketEntry/')) {
        delayed = true;
        startedResolve();
        return gate.then(() => originalGetItem.call(localforage, key, callback));
      }
      return originalGetItem.call(localforage, key, callback);
    };

    const batch = model.add_multi(['EP1000000A1']);
    await started;
    let settled = false;
    batch.then(() => { settled = true; }, () => { settled = true; });
    await new Promise((resolve) => setTimeout(resolve, 25));

    const pendingBeforeRelease = !settled;
    release();
    const outcome = await batch.then(() => 'resolved', () => 'rejected');
    localforage.getItem = originalGetItem;

    return {
      pendingBeforeRelease,
      outcome,
      live: model.get('entries').map((entry) => entry.get('number')),
    };
  });

  expect(result.pendingBeforeRelease).toBe(true);
  expect(result.outcome).toBe('resolved');
  expect(result.live).toEqual(['EP1000000A1']);
});

test('invalidates the collection cache as bulk entries become live', async ({ page }) => {
  await createProject(page, 'Bulk cache');

  const result = await page.evaluate(async () => {
    const model = window.navigatorApp.basketModel;
    const localforage = window.Backbone.localforage.localforageInstance;
    const originalSetItem = localforage.setItem;
    const basketKey = model.sync.localforageKey;

    // Prime the memoized collection with the empty basket.
    const before = model.get_numbers();

    let release;
    const gate = new Promise((resolve) => { release = resolve; });
    let startedResolve;
    const started = new Promise((resolve) => { startedResolve = resolve; });
    let entryWrites = 0;
    localforage.setItem = function(key, value, callback) {
      if (String(key).startsWith('BasketEntry/')) {
        entryWrites += 1;
        if (entryWrites === 2) {
          startedResolve();
          return gate.then(() => originalSetItem.call(localforage, key, value, callback));
        }
      }
      return originalSetItem.call(localforage, key, value, callback);
    };

    const batch = model.add_multi(['EP1000000A1', 'US1234567A']);
    await started;
    const during = model.get_numbers();
    const live = model.get('entries').map((entry) => entry.get('number'));
    release();
    await batch;
    localforage.setItem = originalSetItem;

    return {
      before,
      during,
      live,
      after: model.get_numbers(),
      stored: (await localforage.getItem(basketKey)).entries,
    };
  });

  expect(result.before).toEqual([]);
  expect(result.during).toEqual(['EP1000000A1']);
  expect(result.live).toEqual(['EP1000000A1']);
  expect(result.after.sort()).toEqual(['EP1000000A1', 'US1234567A']);
  expect(result.stored).toHaveLength(2);
});

test('invalidates the collection cache when a seen update rolls back', async ({ page }) => {
  await createProject(page, 'Seen rollback');

  const result = await page.evaluate(async () => {
    const model = window.navigatorApp.basketModel;
    const localforage = window.Backbone.localforage.localforageInstance;
    const originalSetItem = localforage.setItem;

    await model.add('EP1000000A1');
    const entry = model.get_entry_by_number('EP1000000A1');
    entry.set('seen', true);
    await model.persist_entry(entry);
    model.invalidate_cache();

    const before = model.get_numbers({seen: true});

    let rejectWrite;
    const gate = new Promise((resolve, reject) => { rejectWrite = reject; });
    let startedResolve;
    const started = new Promise((resolve) => { startedResolve = resolve; });
    let delayed = false;
    localforage.setItem = function(key) {
      if (!delayed && key === entry.sync.localforageKey) {
        delayed = true;
        startedResolve();
        return gate;
      }
      return originalSetItem.apply(localforage, arguments);
    };

    const add = model.add('EP1000000A1', {reset_seen: true});
    await started;

    // Simulate another cache purge while the temporary Seen state is live.
    model.invalidate_cache();
    const during = model.get_numbers({seen: true});

    rejectWrite(new Error('forced seen failure'));
    const outcome = await add.then(() => 'resolved', () => 'rejected');
    localforage.setItem = originalSetItem;

    return {
      before,
      during,
      outcome,
      seen: entry.get('seen'),
      after: model.get_numbers({seen: true}),
    };
  });

  expect(result.before).toEqual(['EP1000000A1']);
  expect(result.during).toEqual([]);
  expect(result.outcome).toBe('rejected');
  expect(result.seen).toBe(true);
  expect(result.after).toEqual(['EP1000000A1']);
});

test('deactivates the collection when project basket entries fail to load', async ({ page }) => {
  await createProject(page, 'Activation failure');

  await page.evaluate(() => {
    window.navigatorApp.metadata.set('reviewmode', true);
    window.navigatorApp.projectWorkspace.show('review');
  });
  await expect(page.locator('#project-workspace-tab-review')).toHaveClass(/active/);

  await page.evaluate(() => {
    const app = window.navigatorApp;
    const basket = app.basketModel;
    window.__basket = basket;
    window.__fetchEntries = basket.fetch_entries;
    basket.fetch_entries = () => Promise.reject(new Error('forced entries failure'));
    app.project_activate(app.project);
  });

  await expect(page.locator('md-gb-snackbar [part="label"]').filter({
    hasText: 'Could not load the document collection for project "Activation failure". Please try again.',
  })).toHaveCount(1);
  await expect.poll(
    () => page.evaluate(() => Boolean(window.navigatorApp.basketModel))
  ).toBe(false);
  await expect.poll(
    () => page.evaluate(() => window.navigatorApp.metadata.get('reviewmode'))
  ).toBe(false);
  await expect(page.locator('#project-workspace-tab-search')).toHaveClass(/active/);
  await expect(page.locator('#project-workspace-tab-review')).not.toHaveClass(/active/);

  await page.evaluate(() => {
    window.__basket.fetch_entries = window.__fetchEntries;
    window.navigatorApp.project_activate(window.navigatorApp.project);
  });
  await expect.poll(
    () => page.evaluate(() => Boolean(window.navigatorApp.basketModel))
  ).toBe(true);
});

test('restores collection input when adding fails', async ({ page }) => {
  await createProject(page, 'Add failure');
  await openBasketEditor(page);

  await page.evaluate(() => {
    const localforage = window.Backbone.localforage.localforageInstance;
    const basketKey = window.navigatorApp.basketModel.sync.localforageKey;
    window.__setItem = localforage.setItem;
    localforage.setItem = function(key) {
      if (key === basketKey) {
        return Promise.reject(new Error('forced add failure'));
      }
      return window.__setItem.apply(localforage, arguments);
    };
  });

  await page.locator(basketInput).fill('EP1000000A1, WO2024012345A1');
  await page.locator(basketInput).press('Enter');

  await expect(page.locator('md-gb-snackbar [part="label"]')).toHaveText(
    'Could not add all documents to the collection. Please try again.'
  );
  await expect(page.locator(basketInput)).toHaveValue(
    'EP1000000A1, WO2024012345A1'
  );
  await expect(page.locator(basketItems)).toHaveCount(0);

  await page.evaluate(() => {
    const localforage = window.Backbone.localforage.localforageInstance;
    localforage.setItem = window.__setItem;
  });
  await page.locator(basketInput).press('Enter');
  await expect(page.locator(basketItems)).toHaveCount(2);
});

test('handles result dialog collection failures', async ({ page }) => {
  await page.route('**/api/analytics/daterange/newest**', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify([{pubnumber: 'EP1000000A1'}]),
    })
  );

  await page.locator('#querybuilder-flavor-chooser [data-value="comfort"]').click();
  await page.locator('#querybuilder-comfort-form input[name="applicant"]').fill('ACME');
  await page.evaluate(() => {
    window.__userHasModule = window.navigatorApp.user_has_module;
    window.navigatorApp.user_has_module = () => true;
    window.navigatorApp.trigger('application:ready');
    document.querySelector('.analytics-daterange-button[data-kind="newest"]').click();
  });

  const dialog = page.locator('#result-view');
  await expect(dialog).toBeVisible();
  const basketButton = dialog.locator('#result-to-basket-button');
  await expect(basketButton).toBeVisible();

  await page.evaluate(() => {
    const model = window.navigatorApp.basketModel;
    window.__addMultiCalls = 0;
    window.__originalAddMulti = model.add_multi;
    model.add_multi = function() {
      window.__addMultiCalls += 1;
      return new Promise((resolve, reject) => {
        window.__settleAdd = {resolve, reject};
      });
    };
  });

  const indicator = dialog.locator('#result-to-basket-indicator');
  const snackbarLabel = page.locator('md-gb-snackbar [part="label"]');

  // A second click while the first request is pending is ignored.
  await page.evaluate(() => {
    const button = document.querySelector('#result-to-basket-button');
    button.click();
    button.click();
  });
  await expect.poll(() => page.evaluate(() => window.__addMultiCalls)).toBe(1);
  await expect.poll(() => page.evaluate(() => Boolean(window.__settleAdd))).toBe(true);
  await expect(indicator).toHaveClass(/glyphicon-spin/);
  await expect(basketButton).toHaveClass(/disabled/);

  await page.evaluate(() => window.__settleAdd.reject(new Error('forced')));
  await expect(snackbarLabel.filter({
    hasText: 'Could not add all patent numbers to the document collection. Please try again.',
  })).toHaveCount(1);
  await expect(indicator).toHaveClass(/glyphicon-plus/);
  await expect(indicator).not.toHaveClass(/glyphicon-spin/);
  await expect(basketButton).not.toHaveClass(/disabled/);

  await page.evaluate(() => { window.__settleAdd = null; });
  await basketButton.click();
  await expect.poll(() => page.evaluate(() => Boolean(window.__settleAdd))).toBe(true);
  await page.evaluate(() => window.__settleAdd.resolve());
  await expect(snackbarLabel.filter({
    hasText: 'Added 1 patent numbers to document collection.',
  })).toHaveCount(1);
  await expect(indicator).toHaveClass(/glyphicon-plus/);
  await expect(indicator).not.toHaveClass(/glyphicon-spin/);

  await page.evaluate(() => {
    window.navigatorApp.basketModel.add_multi = window.__originalAddMulti;
    window.navigatorApp.user_has_module = window.__userHasModule;
  });
});

test('removes documents from viewport and result actions', async ({ page }) => {
  await createProject(page, 'Remove actions');
  await page.evaluate(() => window.navigatorApp.basketModel.add('EP1000000A1'));
  await expect.poll(() => page.evaluate(
    () => window.navigatorApp.basketModel.get('entries').length
  )).toBe(1);

  await page.evaluate(() => {
    const viewport = window.navigatorApp.viewport;
    const original = viewport.get_document_number_in_focus;
    viewport.get_document_number_in_focus = () => 'EP1000000A1';
    viewport.document_remove_basket();
    viewport.get_document_number_in_focus = original;
  });
  await expect.poll(() => page.evaluate(
    () => window.navigatorApp.basketModel.get('entries').length
  )).toBe(0);

  await page.evaluate(() => {
    window.navigatorApp.basketModel.add('EP1000000A1');
    const button = document.createElement('button');
    button.className = 'remove-patent-number';
    button.dataset.patentNumber = 'EP1000000A1';
    document.body.append(button);
    window.navigatorApp.basket_activate(window.navigatorApp.basketModel);
  });
  await expect.poll(() => page.evaluate(
    () => window.navigatorApp.basketModel.get('entries').length
  )).toBe(1);

  await page.locator('button.remove-patent-number').click();
  await expect.poll(() => page.evaluate(
    () => window.navigatorApp.basketModel.get('entries').length
  )).toBe(0);
});

test('copies literal null document numbers as strings', async ({ page }) => {
  await createProject(page, 'Clipboard strings');
  await page.evaluate(() => window.navigatorApp.basketModel.add_multi([
    'null', 'EP1000000A1',
  ]));
  await openBasketEditor(page);
  await page.context().grantPermissions(['clipboard-read', 'clipboard-write']);

  const visible = (
    await page.locator('.basket-editor-item-number').allTextContents()
  ).map((number) => number.trim());
  expect(visible.sort()).toEqual(['EP1000000A1', 'null']);

  await page.locator('#basket-editor-copy-button').click();
  await expect.poll(
    () => page.evaluate(() => navigator.clipboard.readText())
  ).toBe(visible.join('\n'));
});

test('notifies document controls for committed bulk entries', async ({ page }) => {
  await createProject(page, 'Bulk events');

  const result = await page.evaluate(async () => {
    const model = window.navigatorApp.basketModel;
    const localforage = window.Backbone.localforage.localforageInstance;
    const basketKey = model.sync.localforageKey;
    const originalSetItem = localforage.setItem;
    const events = [];
    model.on('change:add', (entry, number) => events.push(number));

    await model.add_multi(['EP1000000A1', 'US1234567A']);
    const successEvents = events.slice();

    events.length = 0;
    let basketWrites = 0;
    localforage.setItem = function(key) {
      if (key === basketKey) {
        basketWrites += 1;
        if (basketWrites === 2) {
          return Promise.reject(new Error('forced commit failure'));
        }
      }
      return originalSetItem.apply(localforage, arguments);
    };
    const partial = await model.add_multi([
      'DE1000000A1', 'WO2024012345A1',
    ]).then(() => 'resolved', () => 'rejected');
    localforage.setItem = originalSetItem;

    return {
      successEvents,
      partialEvents: events,
      partial,
      live: model.get('entries').map((entry) => entry.get('number')),
    };
  });

  expect(result.successEvents.sort()).toEqual(['EP1000000A1', 'US1234567A']);
  expect(result.partial).toBe('rejected');
  expect(result.partialEvents).toEqual(['DE1000000A1']);
  expect(result.live.sort()).toEqual([
    'DE1000000A1', 'EP1000000A1', 'US1234567A',
  ]);
});

test('covers document add and seen edge cases', async ({ page }) => {
  await createProject(page, 'Document action edges');

  const result = await page.evaluate(async () => {
    const app = window.navigatorApp;
    const calls = [];
    const originalAdd = app.add_to_basket;
    const originalDocuments = app.documents;
    app.add_to_basket = function(numbers, options) {
      calls.push({numbers, options});
      return Promise.resolve();
    };
    app.documents = {
      each: function(callback) {
        callback({get_patent_number: () => 'EP1000000A1'});
      },
    };

    const addButton = document.createElement('button');
    addButton.className = 'add-patent-number';
    addButton.dataset.patentNumber = 'US1234567A';
    document.body.append(addButton);
    const addAllButton = document.createElement('button');
    addAllButton.id = 'basket-add-all-documents';
    document.body.append(addAllButton);

    app.basket_bind_actions();
    addButton.click();
    addAllButton.click();

    app.add_to_basket = originalAdd;
    app.documents = originalDocuments;
    addButton.remove();
    addAllButton.remove();

    const emptyRate = await app.document_rate('', 3, false).then(
      () => 'resolved', () => 'rejected'
    );

    await app.document_mark_seen('US1234567A');
    const seenEntry = app.basketModel.get_entry_by_number('US1234567A');

    const localforage = window.Backbone.localforage.localforageInstance;
    const originalSetItem = localforage.setItem;
    let entryWrites = 0;
    localforage.setItem = function(key, value, callback) {
      if (String(key).startsWith('BasketEntry/')) {
        entryWrites += 1;
        if (entryWrites === 2) {
          return Promise.reject(new Error('forced seen failure'));
        }
      }
      return originalSetItem.apply(localforage, arguments);
    };
    await app.document_mark_seen('DE1000000A1');
    localforage.setItem = originalSetItem;
    const failedSeenEntry = app.basketModel.get_entry_by_number('DE1000000A1');

    return {
      calls,
      emptyRate,
      seen: Boolean(seenEntry && seenEntry.get('seen')),
      failedEntryPresent: Boolean(failedSeenEntry),
      failedSeen: Boolean(failedSeenEntry && failedSeenEntry.get('seen')),
      entryWrites,
    };
  });

  expect(result.calls).toEqual([
    {numbers: 'US1234567A', options: undefined},
    {numbers: ['EP1000000A1'], options: {reset_seen: true}},
  ]);
  expect(result.emptyRate).toBe('resolved');
  expect(result.seen).toBe(true);
  expect(result.failedEntryPresent).toBe(true);
  expect(result.failedSeen).toBe(false);
  expect(result.entryWrites).toBe(2);
});

test('reports collection removal failures', async ({ page }) => {
  await createProject(page, 'Remove failure');
  await openBasketEditor(page);
  await page.locator(basketInput).fill('EP1000000A1');
  await page.locator(basketInput).press('Enter');
  await expect(page.locator(basketItems)).toHaveCount(1);

  await page.evaluate(() => {
    const localforage = window.Backbone.localforage.localforageInstance;
    const basketKey = window.navigatorApp.basketModel.sync.localforageKey;
    window.__setItem = localforage.setItem;
    localforage.setItem = function(key) {
      if (key === basketKey) {
        return Promise.reject(new Error('forced remove failure'));
      }
      return window.__setItem.apply(localforage, arguments);
    };
  });

  await page.locator(
    '.basket-editor-item-remove[data-document-number="EP1000000A1"]'
  ).click();
  await expect(page.locator('md-gb-snackbar [part="label"]')).toHaveText(
    'Could not remove the document from the collection. Please try again.'
  );
  await expect(page.locator(basketItems)).toHaveCount(1);

  await page.evaluate(() => {
    const localforage = window.Backbone.localforage.localforageInstance;
    localforage.setItem = window.__setItem;
  });
  await page.locator(
    '.basket-editor-item-remove[data-document-number="EP1000000A1"]'
  ).click();
  await expect(page.locator(basketItems)).toHaveCount(0);
});

test('clears entries whose numbers are invalid selectors', async ({ page }) => {
  await createProject(page, 'Selector clear');

  const result = await page.evaluate(async () => {
    const model = window.navigatorApp.basketModel;
    const localforage = window.Backbone.localforage.localforageInstance;
    await model.add_multi(['EP[', 'US1234567A']);
    const liveBefore = model.get('entries').map((entry) => entry.get('number'));
    const storedBefore = (
      await localforage.getItem(model.sync.localforageKey)
    ).entries;
    const outcome = await model.clear().then(
      () => 'resolved', () => 'rejected'
    );
    const stored = await localforage.getItem(model.sync.localforageKey);
    return {
      liveBefore,
      storedBefore,
      outcome,
      live: model.get('entries').map((entry) => entry.get('number')),
      stored: stored.entries,
    };
  });

  expect(result.liveBefore.sort()).toEqual(['EP[', 'US1234567A']);
  expect(result.storedBefore).toHaveLength(2);
  expect(result.outcome).toBe('resolved');
  expect(result.live).toEqual([]);
  expect(result.stored).toEqual([]);
});

test('reports rating and add action failures', async ({ page }) => {
  await createProject(page, 'Action failures');
  await openBasketEditor(page);
  await page.locator(basketInput).fill('EP1000000A1');
  await page.locator(basketInput).press('Enter');
  await expect(page.locator(basketItems)).toHaveCount(1);

  const snackbarLabel = page.locator('md-gb-snackbar [part="label"]');

  // A rejected rating write restores the previous score.
  await page.evaluate(() => {
    const localforage = window.Backbone.localforage.localforageInstance;
    const entry = window.navigatorApp.basketModel.get_entry_by_number(
      'EP1000000A1'
    );
    window.__setItem = localforage.setItem;
    window.__entryKey = window.navigatorApp.basketModel.entry_storage_key(entry);
    localforage.setItem = function(key) {
      if (key === window.__entryKey) {
        return Promise.reject(new Error('forced rating failure'));
      }
      return window.__setItem.apply(localforage, arguments);
    };
  });

  await page.locator('.basket-editor-item-rating img[alt="3"]').click();
  await expect(snackbarLabel.filter({
    hasText: 'Could not save the rating. Please try again.',
  })).toHaveCount(1);
  await expect.poll(() => page.evaluate(
    () => window.navigatorApp.basketModel.get_entry_by_number(
      'EP1000000A1'
    ).get('score')
  )).toBeUndefined();

  await page.evaluate(() => {
    const localforage = window.Backbone.localforage.localforageInstance;
    localforage.setItem = window.__setItem;
  });
  await page.locator('.basket-editor-item-rating img[alt="3"]').click();
  await expect.poll(() => page.evaluate(
    () => Number(window.navigatorApp.basketModel.get_entry_by_number(
      'EP1000000A1'
    ).get('score'))
  )).toBe(3);

  // A failed add reports and leaves the number out of the collection.
  await page.evaluate(async () => {
    const localforage = window.Backbone.localforage.localforageInstance;
    const basketKey = window.navigatorApp.basketModel.sync.localforageKey;
    window.__setItem = localforage.setItem;
    localforage.setItem = function(key) {
      if (key === basketKey) {
        return Promise.reject(new Error('forced add failure'));
      }
      return window.__setItem.apply(localforage, arguments);
    };
    await window.navigatorApp.document_rate('US1234567A', 3, false);
    localforage.setItem = window.__setItem;
  });
  await expect(snackbarLabel.filter({
    hasText: 'Could not add the document to the collection. Please try again.',
  })).toHaveCount(1);
  await expect(page.locator(
    '.basket-editor-item[data-document-number="US1234567A"]'
  )).toHaveCount(0);

  // Add-action failures for single and bulk document lists.
  await page.evaluate(async () => {
    const localforage = window.Backbone.localforage.localforageInstance;
    const basketKey = window.navigatorApp.basketModel.sync.localforageKey;
    window.__setItem = localforage.setItem;
    localforage.setItem = function(key) {
      if (key === basketKey) {
        return Promise.reject(new Error('forced action failure'));
      }
      return window.__setItem.apply(localforage, arguments);
    };
    await window.navigatorApp.add_to_basket(['DE1000000A1', 'WO2024012345A1']);
    localforage.setItem = window.__setItem;
  });
  await expect(snackbarLabel.filter({
    hasText: 'Could not add the documents to the collection. Please try again.',
  })).toHaveCount(1);

  // The background Seen path settles without adding on failure.
  await page.evaluate(async () => {
    const localforage = window.Backbone.localforage.localforageInstance;
    const basketKey = window.navigatorApp.basketModel.sync.localforageKey;
    window.__setItem = localforage.setItem;
    localforage.setItem = function(key) {
      if (key === basketKey) {
        return Promise.reject(new Error('forced seen failure'));
      }
      return window.__setItem.apply(localforage, arguments);
    };
    await window.navigatorApp.document_mark_seen('WO2024012345A1');
    localforage.setItem = window.__setItem;
  });
  await expect(page.locator(
    '.basket-editor-item[data-document-number="WO2024012345A1"]'
  )).toHaveCount(0);

  await page.evaluate(() => window.navigatorApp.add_to_basket('US1234567A'));
  await expect(page.locator(
    '.basket-editor-item[data-document-number="US1234567A"]'
  )).toHaveCount(1);
});

test('reports collection storage failures', async ({ page }) => {
  await createProject(page, 'Storage failure');
  await openBasketEditor(page);
  await page.locator(basketInput).fill('EP1000000A1');
  await page.locator(basketInput).press('Enter');
  await expect(page.locator(basketItems)).toHaveCount(1);

  await page.evaluate(() => {
    const localforage = window.Backbone.localforage.localforageInstance;
    window.__setItem = localforage.setItem;
    localforage.setItem = () => Promise.reject(
      new Error('forced storage failure')
    );
  });

  await page.locator('#basket-editor-clear-button').click();
  const dialog = page.locator('md-dialog');
  await expect(dialog).toContainText('Remove all documents from the collection?');
  await dialog.locator('[value="confirm"]').click();

  await expect(page.locator('md-gb-snackbar [part="label"]')).toHaveText(
    'Could not clear the collection. Please try again.'
  );
  await expect(page.locator(basketItems)).toHaveCount(1);

  await page.evaluate(() => {
    const localforage = window.Backbone.localforage.localforageInstance;
    localforage.setItem = window.__setItem;
  });
});

test('filters seen, dismissed, rated, and new collection items', async ({ page }) => {
  await createProject(page, 'Filter test');
  await pasteNumbers(page, 'EP1000000A1\nUS1234567A\nWO2024012345A1\nDE1000000A1');
  await expectBasket(page, [
    'EP1000000A1', 'US1234567A', 'WO2024012345A1', 'DE1000000A1',
  ]);

  await page.evaluate(() => {
    window.navigatorApp.document_rate('EP1000000A1', 3, false);
    window.navigatorApp.document_rate('US1234567A', null, true);
    const entry = window.navigatorApp.basketModel.get_entry_by_number(
      'WO2024012345A1'
    );
    return new Promise((resolve) => entry.save({seen: true}, {success: resolve}));
  });

  await page.waitForFunction(() => {
    const basket = window.navigatorApp.basketModel;
    return (
      basket.get_entry_by_number('EP1000000A1')?.get('score') === 3 &&
      basket.get_entry_by_number('US1234567A')?.get('dismiss') === true &&
      basket.get_entry_by_number('WO2024012345A1')?.get('seen') === true
    );
  });

  await openBasketEditor(page);
  await expect(page.locator(basketItems)).toHaveCount(4);
  await expect(page.locator('#basket-filter-all')).toHaveText('All');
  await expect(page.locator('.basket-editor-filters label')).toHaveText([
    'New', 'Dismissed', 'Rated', 'Seen',
  ]);
  await expect(page.locator(
    '.basket-editor-item[data-document-number="EP1000000A1"] .basket-editor-item-meta .badge'
  )).toHaveText('Rated');
  await expect(page.locator(
    '.basket-editor-item[data-document-number="US1234567A"] .basket-editor-item-meta .badge'
  )).toHaveText('Dismissed');
  await expect(page.locator(
    '.basket-editor-item[data-document-number="WO2024012345A1"] .basket-editor-item-meta .badge'
  )).toHaveText('Seen');
  await expect(page.locator(
    '.basket-editor-item[data-document-number="DE1000000A1"] .basket-editor-item-meta .badge'
  )).toHaveText('New');
  await expect(page.locator('.basket-editor-item-heading .badge')).toHaveCount(0);

  // The dismissed item also updates the rating widget's blocked icon.
  await expect(page.locator(
    '.basket-editor-item[data-document-number="US1234567A"] input[name="dismiss"]'
  )).toHaveValue('true');

  // Copy the whole visible collection in DOM order.
  await page.context().grantPermissions(['clipboard-read', 'clipboard-write']);
  const visibleNumbers = (
    await page.locator('.basket-editor-item-number').allTextContents()
  ).map((number) => number.trim());
  await page.locator('#basket-editor-copy-button').click();
  await expect.poll(
    () => page.evaluate(() => navigator.clipboard.readText())
  ).toBe(visibleNumbers.join('\n'));

  // Unchecking a category filters its documents out.
  await page.locator('label[for="basket-filter-rated"]').click();
  await expect(page.locator(basketItems)).toHaveCount(3);
  await expect(page.locator('.basket-editor-entry-count')).toHaveText(
    '3 of 4 documents'
  );
  await expect(page.locator(
    '.basket-editor-item[data-document-number="EP1000000A1"]'
  )).toHaveCount(0);

  await page.locator('label[for="basket-filter-dismissed"]').click();
  await expect(page.locator(basketItems)).toHaveCount(2);

  // "All" restores every category filter.
  await page.locator('#basket-filter-all').click();
  await expect(page.locator(basketItems)).toHaveCount(4);
  for (const name of ['new', 'dismissed', 'rated', 'seen']) {
    await expect(page.locator(`#basket-filter-${name}`)).toBeChecked();
  }
  await expect(page.locator('.basket-editor-entry-count')).toHaveText(
    '4 documents'
  );

  await page.locator('label[for="basket-filter-rated"]').click();
  await page.locator('label[for="basket-filter-dismissed"]').click();
  await page.locator('label[for="basket-filter-seen"]').click();
  await expect(page.locator(basketItems)).toHaveCount(1);
  await expect(page.locator('.basket-editor-entry-count')).toHaveText(
    '1 of 4 documents'
  );

  // Copying follows the active filters.
  await page.locator('#basket-editor-copy-button').click();
  await expect.poll(() => page.evaluate(() => navigator.clipboard.readText()))
    .toBe('DE1000000A1');

  await page.locator('label[for="basket-filter-new"]').click();
  await expect(page.locator(basketItems)).toHaveCount(0);
  await expect(page.locator('.basket-editor-entry-count')).toHaveText(
    '0 of 4 documents'
  );
  await expect(page.locator('#basket-editor-empty-text')).toHaveText(
    'No documents match the active filters.'
  );
  await expect(page.locator('#basket-editor-copy-button')).toBeDisabled();
  await expect(page.locator('#basket-editor-clear-button')).toBeEnabled();

  await page.locator('#basket-filter-all').click();
  await expect(page.locator(basketItems)).toHaveCount(4);
  await expect(page.locator('.basket-editor-entry-count')).toHaveText(
    '4 documents'
  );
  await expect(page.locator('#basket-editor-copy-button')).toBeEnabled();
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

test('styles collection controls and keeps counter popovers working', async ({ page }) => {
  await expect(page.locator('.basket-status')).toBeVisible();
  await expect(page.locator('.basket-controls')).toHaveCount(0);
  await expect(page.locator('.basket-actions')).toHaveCount(0);

  await page.locator(editTab).click();
  await expect(page.locator(editTab)).toHaveClass(/active/);
  await expect(page.locator('#project-workspace-pane-edit')).toBeVisible();
  await expect(page.locator('.basket-status')).toBeVisible();

  await page.locator('#basket-entry-count-button').hover();
  const popover = page.locator('.popover.show');
  await expect(popover).toBeVisible();
  await expect(popover).toContainText('Number of rated documents');
});

test('warns when an empty basket is reviewed', async ({ page }) => {
  await expectBasket(page, []);
  await page.locator(reviewTab).click();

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
  test.slow();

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

  await openBasketEditor(page);
  await expect(page.locator(
    '.basket-editor-item[data-document-number="EP1000000A1"] .basket-editor-item-meta .badge'
  )).toHaveText('Rated');

  expect(warnings).toEqual([]);
});
