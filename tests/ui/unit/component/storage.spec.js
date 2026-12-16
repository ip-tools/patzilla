// (c) 2014-2026 Andreas Motl <andreas.motl@ip-tools.org>
// Exercise local database storage helpers.
const { test, expect } = require('../../coverage.fixture');
const { open_modules } = require('../support');

test.use({ storageState: { cookies: [], origins: [] } });

test('imports, exports, and resets the local database', async ({ page }) => {
  await open_modules(page);
  const result = await page.evaluate(async () => {
    const storage = navigatorApp.storage;
    const calls = { notify: [], triggers: [], exported: [], cleared: [], files: [] };
    const original = {
      ui: navigatorApp.ui,
      trigger: navigatorApp.trigger,
      dbreset: storage.dbreset,
      export_json_file: storage.export_json_file,
      open_json_file: storage.open_json_file,
    };
    navigatorApp.ui = {
      notify: (message, options) => calls.notify.push({ message, options }),
      confirm: () => $.Deferred().resolve().promise(),
    };
    navigatorApp.trigger = (name) => calls.triggers.push(name);
    storage.export_json_file = (name, data) => calls.exported.push({ name, data });
    storage.dbreset = (options) => calls.cleared.push(options);

    const database = {
      metadata: {
        type: 'patzilla.navigator.database',
        description: 'test',
      },
      database: {
        Alpha: { value: 1 },
        Project: ['Project/one'],
        Comment: ['Comment/one'],
      },
    };
    const attempt = (promise) => promise.then(
      (value) => value,
      (error) => error
    );

    const invalid_dataurl = await attempt(storage.dbimport('database', 'data:bad'));
    const invalid_json = await attempt(storage.dbimport('database', '{bad'));
    const wrong_type = await attempt(storage.dbimport('database', JSON.stringify({
      metadata: { type: 'wrong' },
      database: {},
    })));
    const empty_database = await attempt(storage.dbimport('database', JSON.stringify({
      metadata: { type: 'patzilla.navigator.database' },
      database: null,
    })));
    const valid = await attempt(storage.dbimport('database', JSON.stringify(database)));
    const legacy = await attempt(storage.dbimport('database', JSON.stringify({
      metadata: { type: 'elmyra.ipsuite.navigator.database' },
      database: { Legacy: { value: 2 } },
    })));
    const project = await attempt(storage.dbimport('project', JSON.stringify({
      metadata: { type: 'patzilla.navigator.project' },
      database: { Project: ['Project/two'] },
    })));

    const dump = await storage.dump();
    storage.dbexport();
    storage.export_json_file('ip-navigator-database', dump);
    storage.export_json_file('ip-navigator-empty', {});
    storage.dbreset({ shutdown_gui: true });
    const confirmed = await storage.confirm_load_data();

    const invalid_file = await storage.open_json_file({
      files: [new File(['x'], 'file.txt', { type: 'text/plain' })],
    }).then(() => null, (error) => error);
    const missing_file = await storage.open_json_file({ files: [] });
    const valid_file = await storage.open_json_file({
      files: [new File([JSON.stringify(database)], 'file.json', {
        type: 'application/json',
      })],
    });

    navigatorApp.ui = original.ui;
    navigatorApp.trigger = original.trigger;
    storage.dbreset = original.dbreset;
    storage.export_json_file = original.export_json_file;
    storage.open_json_file = original.open_json_file;

    return {
      calls,
      results: {
        invalid_dataurl,
        invalid_json,
        wrong_type,
        empty_database,
        valid,
        legacy,
        project,
        confirmed,
        invalid_file,
        missing_file,
        valid_file: JSON.parse(valid_file),
        dump_type: dump.metadata.type,
        dump_version: dump.metadata.database_version,
      },
    };
  });

  expect(result.results.invalid_dataurl).toContain('Data URL format is invalid');
  expect(result.results.invalid_json).toContain('JSON format is invalid');
  expect(result.results.wrong_type).toContain('Import format');
  expect(result.results.empty_database).toContain('Import file is empty');
  expect(result.results.valid).toBeUndefined();
  expect(result.results.legacy).toBeUndefined();
  expect(result.results.project).toBeUndefined();
  expect(result.results.dump_type).toBe('patzilla.navigator.database');
  expect(result.results.dump_version).toBe('1.0.0');
  expect(result.results.invalid_file).toContain('File type is');
  expect(result.results.missing_file).toBeUndefined();
  expect(result.results.valid_file.database.Alpha).toEqual({ value: 1 });
  expect(result.calls.exported.length).toBeGreaterThanOrEqual(2);
  expect(result.calls.cleared.length).toBe(1);
  expect(result.calls.triggers).toContain('projects:initialize');
  expect(result.calls.notify.some((entry) => entry.message.includes('successfully'))).toBeTruthy();
});
