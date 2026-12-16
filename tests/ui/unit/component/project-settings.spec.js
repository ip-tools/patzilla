// (c) 2014-2026 Andreas Motl <andreas.motl@ip-tools.org>
// Exercise project settings component behavior.
const { test, expect } = require('../../coverage.fixture');
const { open_modules } = require('../support');

test.use({ storageState: { cookies: [], origins: [] } });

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
