// (c) 2014-2026 Andreas Motl <andreas.motl@ip-tools.org>
// Exercise shared issue reporter and project settings helpers.
const { test, expect } = require('../coverage.fixture');
const { open_modules } = require('./support');

test.use({ storageState: { cookies: [], origins: [] } });

test('reports issues through the dialog and backend', async ({ page }) => {
  await page.route(
    (url) => url.pathname === '/api/util/issue/report',
    (route) => route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({ ok: true }),
    })
  );
  await page.route(
    (url) => url.pathname === '/api/util/issue/fail',
    (route) => route.fulfill({ status: 500, body: 'failure' })
  );

  await open_modules(page);
  const result = await page.evaluate(async () => {
    const require = window.__webpackRequire;
    const { IssueReporterGui } = require(
      '../../../patzilla-ui/common/issuereporter.js'
    );
    const gui = new IssueReporterGui();
    const original_reporter_send = gui.reporter.send;
    const calls = { alerts: [], sent: [] };
    const original_alert = navigatorApp.ui.user_alert;
    navigatorApp.ui.user_alert = (message, kind) => calls.alerts.push({ message, kind });

    const trigger = $(
      '<button class="report-issue-problem" ' +
        'data-dialog-what="problem" data-dialog-remark="Something broke" ' +
        'data-report-origin="ui" data-report-kind="problem" ' +
        'data-report-item="menu" data-report-html="#report-html"></button>'
    ).appendTo('body');
    $('#report-html').remove();
    $('body').append('<div id="report-html"><p>Current state</p></div>');

    gui.setup_ui();
    trigger.trigger('click');
    const dialog_created = $('#issue-reporter-dialog').length;
    const dialog_what = $('#issue-reporter-what').val();
    const dialog_remark = $('#issue-reporter-remark').val();
    const warning = $('#issue-reporter-dialog').hasClass('modal-warning');

    gui.dialog({
      element: trigger,
      what: 'feature',
      remark: 'Please add ...',
    });
    $('#issue-reporter-what').val('feature').trigger('change');
    const feature = {
      warning: $('#issue-reporter-dialog').hasClass('modal-warning'),
      success: $('#issue-reporter-dialog').hasClass('modal-success'),
      label: $('#issue-reporter-label').text(),
    };

    const resolved_send = (report, options) => {
      calls.sent.push({ report: report.toJSON(), options });
      return {
        then: (callback) => {
          callback();
          return { fail: () => {} };
        },
        fail: () => {},
      };
    };
    gui.reporter.send = resolved_send;
    gui.dialog_session = 1;
    $('#issue-reporter-spinner').hide();
    $('#issue-reporter-status').empty();
    await gui.submit({
      element: trigger,
      dialog: { what: 'problem', remark: 'Broken' },
      element_spinner: '#issue-reporter-spinner',
      element_status: '#issue-reporter-status',
      session: 1,
      targets: 'email:support',
    });

    gui.reporter.send = () => ({
      then: () => ({ fail: (callback) => callback() }),
      fail: (callback) => callback(),
    });
    await gui.submit({
      element: trigger,
      dialog: { what: 'problem', remark: 'Broken' },
      element_spinner: '#issue-reporter-spinner',
      element_status: '#issue-reporter-status',
      session: 1,
    });

    gui.reporter.send = () => ({
      then: (callback) => {
        callback();
        return { fail: () => {} };
      },
    });
    await gui.submit({
      element: trigger,
      dialog: { what: 'problem', remark: 'Broken' },
      element_spinner: '#issue-reporter-spinner',
      element_status: '#issue-reporter-status',
      session: 99,
    });

    // Exercise the actual backend submission paths.
    const report = new Backbone.Model({
      meta: { id: '1' },
      application: {},
      environment: {},
    });
    gui.reporter.send = original_reporter_send;
    const reporter = gui.reporter;
    reporter.set('api_url', '/api/util/issue/report');
    const success_send = await reporter.send(report, { targets: 'log' });
    reporter.set('api_url', '/api/util/issue/fail');
    const failure_send = await reporter.send(report, { targets: 'log' }).then(
      () => null,
      (xhr) => xhr.status
    );

    const original_onerror = window.onerror;
    gui.reporter.send = () => ({
      then: (callback) => {
        callback();
        return { fail: () => {} };
      },
    });
    gui.reporter.setup_stacktrace_interceptor({ targets: 'log' });
    window.onerror('Boom', 'app.js', 1, 2, new Error('Boom'));
    await new Promise((resolve) => setTimeout(resolve, 50));
    window.onerror = original_onerror;

    navigatorApp.ui.user_alert = original_alert;
    $('#issue-reporter-dialog').remove();
    trigger.remove();
    $('#report-html').remove();
    return {
      calls,
      dialog_created,
      dialog_what,
      dialog_remark,
      warning,
      feature,
      success_send,
      failure_send,
    };
  });

  expect(result.dialog_created).toBe(1);
  expect(result.dialog_what).toBe('problem');
  expect(result.dialog_remark).toBe('Something broke');
  expect(result.warning).toBeTruthy();
  expect(result.feature.warning).toBeFalsy();
  expect(result.feature.success).toBeTruthy();
  expect(result.feature.label).toContain('Request feature');
  expect(result.calls.sent.length).toBeGreaterThanOrEqual(1);
  expect(result.calls.alerts.some((entry) => entry.kind === 'success')).toBeTruthy();
  expect(result.calls.alerts.some((entry) => entry.kind === 'error')).toBeTruthy();
  expect(result.success_send).toEqual({ ok: true });
  expect(result.failure_send).toBe(500);
});

test('exports project dossiers and handles rename branches', async ({ page }) => {
  await open_modules(page);
  const result = await page.evaluate(async () => {
    const require = window.__webpackRequire;
    const { ProjectSettingsView } = require(
      '../../../patzilla-ui/navigator/workspace/project/settings/settings.js'
    );
    const calls = { exported: [], notify: [], confirm: [] };
    const original = {
      export_json_file: navigatorApp.storage.export_json_file,
      dump: navigatorApp.storage.dump,
      notify: navigatorApp.ui.notify,
      confirm: navigatorApp.ui.confirm,
      project: navigatorApp.project,
    };
    navigatorApp.storage.export_json_file = (name, data) => calls.exported.push({ name, data });
    navigatorApp.storage.dump = () => ({
      then: (callback) => {
        callback(backup());
        return { fail: () => {} };
      },
    });
    navigatorApp.ui.notify = (message) => calls.notify.push(message);
    navigatorApp.ui.confirm = (message) => {
      calls.confirm.push(message);
      return $.Deferred().resolve().promise();
    };

    function backup() {
      return {
        database: {
          'Project/one': {
            name: 'Project one',
            queries: ['one'],
            basket: 'one',
          },
          'Query/one': { expression: 'pn=EP1' },
          'Basket/one': { entries: ['BasketEntry/one'] },
          'BasketEntry/one': { number: 'EP1' },
          'Comment/one': { project: 'one', text: 'note' },
          'Comment/two': { project: 'two', text: 'other' },
        },
        metadata: {
          description: 'Database',
          type: 'patzilla.navigator.database',
        },
      };
    }

    const model = new Backbone.Model({
      id: 'one',
      name: 'Project one',
      mode_fade_seen: true,
      modified: '2020-01-01',
    });
    const collection = new Backbone.Collection([model]);
    collection.sortByField = () => ({ first: () => model });
    navigatorApp.project = model;
    const view = new ProjectSettingsView({
      el: $('<div></div>').appendTo('body')[0],
      model,
      collection,
    });
    view.collection = collection;
    view.render();
    view.render();

    const export_data = view.export_get_project(backup(), 'one');
    view.export_file('one');

    const view_root = $(view.el);
    const rename_input = view_root.find('#project-settings-name');
    const rename_button = view_root.find('#project-rename-button');
    rename_input.val('Project one');
    rename_button.trigger('click');
    rename_input.val('');
    rename_button.trigger('click');
    rename_input.val('Project two');
    model.save = (attributes, options) => {
      options.success();
      return $.Deferred().resolve().promise();
    };
    model.fetch = (options) => {
      model.set('name', 'Project two');
      options.success();
    };
    rename_button.trigger('click');
    const renamed = model.get('name');

    model.fetch = (options) => options.error();
    rename_input.val('Project three');
    rename_button.trigger('click');

    model.save = (attributes, options) => options.error();
    rename_input.val('Project four');
    rename_button.trigger('click');

    navigatorApp.storage.export_json_file = original.export_json_file;
    navigatorApp.storage.dump = original.dump;
    navigatorApp.ui.notify = original.notify;
    navigatorApp.ui.confirm = original.confirm;
    navigatorApp.project = original.project;
    view.destroy();
    return {
      calls,
      export_data,
      renamed,
    };
  });

  expect(result.export_data.name).toBe('Project one');
  expect(result.export_data.database.length).toBeGreaterThan(3);
  expect(result.export_data.database.some((entry) => entry['Comment'])).toBeTruthy();
  expect(result.calls.exported).toHaveLength(1);
  expect(result.calls.exported[0].name).toContain('ip-navigator-project_Project-one');
  expect(result.calls.exported[0].data.metadata.type).toBe('patzilla.navigator.project');
  expect(result.renamed).toBe('Project two');
});
