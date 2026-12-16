// (c) 2014-2026 Andreas Motl <andreas.motl@ip-tools.org>
// Exercise export panel helpers.
const { test, expect } = require('../../coverage.fixture');
const { open_modules } = require('../support');

test.use({ storageState: { cookies: [], origins: [] } });

test('renders and updates the export panel helpers', async ({ page }) => {
  await open_modules(page);
  const result = await page.evaluate(async () => {
    const exporter = navigatorApp.exporter;
    const calls = { status: [], actions: [], exports: [] };
    const original = {
      update_status: exporter.update_status,
      update_action: exporter.update_action,
      export_dossier: exporter.export_dossier,
      get_dossier_data: exporter.get_dossier_data,
      redirect: $.redirect,
      basket: navigatorApp.basketModel,
    };

    exporter.setup_panel();
    exporter.setup_widgets();
    exporter.setup_widgets();
    exporter.setup_screens({ element_spinner: '#spinner', element_status: '#status' });

    exporter.propagate_action_text($('<input data-action-text="Export now">'));
    exporter.update_status('Ready', true, false);
    exporter.update_status('Failed', false, true);
    exporter.update_action('Action', true, false);
    exporter.update_footer_text($('#export-dialog-status-text'), 'Footer', true, true);

    exporter.ttl_slider = {
      getValue: () => 1,
      relayout: () => {},
    };
    const expirations = [1, 2, 3, 4, 99].map((value) => {
      exporter.ttl_slider.getValue = () => value;
      return exporter.get_expiration_time().fromNow();
    });

    navigatorApp.basketModel = {
      id: 'basket',
      get_numbers: () => ['EP1'],
      get_numberlist_url: () => '/navigator/?numberlist=EP1',
      get_numberlist_url_liveview: () => $.Deferred().resolve('/live/EP1').promise(),
    };
    exporter.update_expiration_time();

    exporter.selection = {
      get_state: () => ({ format: { csv: true }, report: {}, media: {} }),
    };
    exporter.prepared_project_id = navigatorApp.project.id;
    exporter.update_status = (text) => calls.status.push(text);
    exporter.export_dossier = (format) => {
      calls.exports.push(format);
      return $.Deferred().resolve().promise();
    };
    exporter.submit({
      element: '#submit',
      element_spinner: '#spinner',
      element_status: '#status',
    });

    exporter.selection.get_state = () => ({ format: { zip: true }, report: {}, media: {} });
    exporter.submit({
      element: '#submit',
      element_spinner: '#spinner',
      element_status: '#status',
    });
    exporter.selection.get_state = () => ({ format: { link_embed: true }, report: {}, media: {} });
    exporter.submit({
      element: '#submit',
      element_spinner: '#spinner',
      element_status: '#status',
    });
    exporter.selection.get_state = () => ({ format: { other: true } });
    exporter.submit({
      element: '#submit',
      element_spinner: '#spinner',
      element_status: '#status',
    });
    exporter.selection.get_state = () => ({ format: {} });
    exporter.submit({
      element: '#submit',
      element_spinner: '#spinner',
      element_status: '#status',
    });
    exporter.prepared_project_id = 'other';
    exporter.submit({
      element: '#submit',
      element_spinner: '#spinner',
      element_status: '#status',
    });

    exporter.get_dossier_data = () => ({
      then: (callback) => {
        callback({ project: 'x' });
        return { fail: () => {} };
      },
    });
    $.redirect = (url, data, method, target) => calls.exports.push({ url, data, method, target });
    await exporter.export_dossier('csv', { report: { claims: true } });

    const original_project = navigatorApp.project;
    const fake_basket = { get_records: () => [] };
    navigatorApp.project = {
      get: (name) => (name === 'basket' ? fake_basket : undefined),
      get_comments: () => ({ toJSON: () => [] }),
      get_queries: () => $.Deferred().resolve([]).promise(),
      toJSON: () => ({ name: 'Project' }),
      id: 'project',
      get_name: () => 'Project',
    };
    exporter.get_dossier_data = original.get_dossier_data;
    const dossier = await exporter.get_dossier_data();
    navigatorApp.project = original_project;

    exporter.update_status = original.update_status;
    exporter.update_action = original.update_action;
    exporter.export_dossier = original.export_dossier;
    exporter.get_dossier_data = original.get_dossier_data;
    $.redirect = original.redirect;
    navigatorApp.basketModel = original.basket;

    return {
      calls,
      expirations,
      dossier: {
        name: dossier.name,
        rated: dossier.collections.rated,
      },
    };
  });

  expect(result.calls.status).toContain('Data export requested.');
  expect(result.calls.status).toContain('Please choose any report or media format.');
  expect(result.calls.status.some((status) => status.includes('There is no other export available')))
    .toBeTruthy();
  expect(result.calls.status).toContain('Output format "other" is not available for export.');
  expect(result.calls.status).toContain('Please select output format.');
  expect(result.calls.status).toContain('Project changed. Please reopen Export.');
  expect(result.calls.exports).toContain('csv');
  expect(result.expirations).toHaveLength(5);
  expect(result.dossier.rated).toEqual([]);
});

test('handles export panel lifecycle and failure branches', async ({ page }) => {
  await open_modules(page);
  const result = await page.evaluate(async () => {
    const exporter = navigatorApp.exporter;
    const calls = [];
    const original_prepare = exporter.prepare_panel;
    const original_selection = exporter.selection;
    const original_dialog = exporter.dialog;
    const original = {
      workspace: navigatorApp.projectWorkspace,
      basket: navigatorApp.basketModel,
      project: navigatorApp.project,
      notify: navigatorApp.ui.notify,
    };
    navigatorApp.ui.notify = (message, options) => calls.push({ notify: message, options });

    const container = $('#export-region');
    const existing = container.children().detach();
    container.remove();
    exporter.dialog = $();
    const missing_panel = exporter.setup_panel();
    $('body').append('<div id="export-region"></div>');
    const created_panel = exporter.setup_panel();
    const reused_panel = exporter.setup_panel();
    exporter.setup_widgets();

    const workspace = {
      active_tab: 'export',
      activate: (tab) => calls.push({ activate: tab }),
    };
    navigatorApp.projectWorkspace = workspace;
    navigatorApp.basketModel = { empty: () => true };
    exporter.set_controls_disabled = (disabled) => calls.push({ disabled });
    exporter.on_basket_activated();
    navigatorApp.basketModel = { empty: () => false };
    exporter.prepare_panel = () => calls.push({ prepared: true });
    exporter.on_basket_activated();
    workspace.active_tab = 'search';
    exporter.on_basket_activated();
    workspace.active_tab = 'export';
    exporter.prepare_panel = () => {};
    exporter.on_project_load();

    navigatorApp.project = null;
    navigatorApp.basketModel = null;
    exporter.prepare_panel = original_prepare;
    const no_project = exporter.prepare_panel();

    exporter.dialog = $(
      '<div><input id="share-link-external"><span id="expiration-time-human"></span></div>'
    );
    exporter.ttl_slider = { getValue: () => 2, relayout: () => {} };
    navigatorApp.basketModel = {
      id: 'basket',
      get_numbers: () => ['EP1'],
      get_numberlist_url: () => '/numberlist',
      get_numberlist_url_liveview: () => ({
        then: (callback, failure) => {
          failure(new Error('share failed'));
        },
      }),
    };
    exporter.update_expiration_time();
    navigatorApp.basketModel.get_numberlist_url_liveview = () => ({
      then: (callback) => callback('/live'),
    });
    exporter.share_link_context = 'different';
    exporter.update_expiration_time();
    const shared_link = exporter.dialog.find('#share-link-external').val();

    exporter.update_footer_text($('#export-dialog-status-text'), 'Footer', true, true);
    exporter.selection = { get_state: () => ({ format: {}, report: {}, media: {} }) };
    exporter.submit({
      element: '#submit',
      element_spinner: '#spinner',
      element_status: '#status',
    });

    exporter.get_dossier_data = () => ({
      then: () => ({ fail: (callback) => callback() }),
    });
    const dossier_failure = await exporter.export_dossier('csv').then(
      () => null,
      () => 'rejected'
    );

    navigatorApp.projectWorkspace = original.workspace;
    navigatorApp.basketModel = original.basket;
    navigatorApp.project = original.project;
    navigatorApp.ui.notify = original.notify;
    exporter.selection = original_selection;
    exporter.dialog = original_dialog;
    exporter.prepare_panel = original_prepare;
    $('body').append(existing);
    return {
      calls,
      missing_panel,
      created_panel,
      reused_panel,
      no_project,
      shared_link,
      dossier_failure,
    };
  });

  expect(result.missing_panel).toBeFalsy();
  expect(result.created_panel).toBeTruthy();
  expect(result.reused_panel).toBeTruthy();
  expect(result.no_project).toBeFalsy();
  expect(result.calls).toEqual(
    expect.arrayContaining([
      { activate: 'search' },
      { prepared: true },
      { disabled: true },
    ])
  );
  expect(result.shared_link).toBe('/live');
  expect(result.dossier_failure).toBe('rejected');
});
