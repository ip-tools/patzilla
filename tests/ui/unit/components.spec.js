// (c) 2014-2026 Andreas Motl <andreas.motl@ip-tools.org>
// Exercise navigator components with focused DOM and state fixtures.
const { test, expect } = require('../coverage.fixture');
const { open_modules } = require('./support');

test.use({ storageState: { cookies: [], origins: [] } });

test('navigates viewport items and collection actions', async ({ page }) => {
  await open_modules(page);
  const result = await page.evaluate(() => {
    const viewport = navigatorApp.viewport;
    const calls = { basket: [], pages: [] };
    const original_basket = navigatorApp.basketModel;
    const original_remove = navigatorApp.remove_from_basket;
    const original_rate = navigatorApp.document_rate;
    const original_set_page = navigatorApp.paginationViewBottom.set_page;

    navigatorApp.basketModel = {
      add: (number) => calls.basket.push({ action: 'add', number }),
    };
    navigatorApp.remove_from_basket = (number) => calls.basket.push({ action: 'remove', number });
    navigatorApp.document_rate = (number, score, dismiss) => {
      calls.basket.push({ action: 'rate', number, score, dismiss });
      return $.Deferred().resolve().promise();
    };
    navigatorApp.paginationViewBottom.set_page = (page) => calls.pages.push(page);

    const entry = $(
      '<div class="ops-collection-entry" data-document-number="EP1">' +
        '<a class="document-anchor" style="position:fixed;top:0;left:0">anchor</a>' +
        '<span id="rate-patent-number-EP1"></span>' +
      '</div>'
    ).appendTo('body');
    entry[0].scrollIntoView();

    const document = viewport.get_document();
    const number = viewport.get_document_number_in_focus();
    const rating = viewport.get_rating_widget('EP1');
    viewport.document_add_basket();
    viewport.document_remove_basket();
    viewport.document_rate(2);
    viewport.activate_rating_widget();

    // Empty document list and the removed-family empty page.
    $('.ops-collection-entry').remove();
    viewport.document_add_basket();
    viewport.document_remove_basket();
    viewport.document_rate(1);
    $('body').append(
      '<div id="family-members-removed-empty-page"></div>' +
      '<button id="next-page-with-results-button" data-next-page="4"></button>'
    );
    viewport.next_item({ paging: true });
    viewport.previous_item({ paging: true });

    // Regular next/previous targets and pagination overlays.
    const first = $(
      '<div class="ops-collection-entry"><a class="document-anchor" ' +
      'style="position:fixed;top:20px;left:0">first</a></div>'
    ).appendTo('body');
    const second = $(
      '<div class="ops-collection-entry"><a class="document-anchor" ' +
      'style="position:fixed;top:40px;left:0">second</a></div>'
    ).appendTo('body');
    first[0].scrollIntoView();
    viewport.next_item({ paging: true });
    viewport.previous_item({ paging: true });

    $('.ops-collection-entry, #family-members-removed-empty-page, ' +
      '#next-page-with-results-button').remove();
    navigatorApp.basketModel = original_basket;
    navigatorApp.remove_from_basket = original_remove;
    navigatorApp.document_rate = original_rate;
    navigatorApp.paginationViewBottom.set_page = original_set_page;

    return {
      calls,
      document: document.length,
      number,
      rating: rating.length,
    };
  });

  expect(result.document).toBe(1);
  expect(result.number).toBe('EP1');
  expect(result.rating).toBe(1);
  expect(result.calls.basket).toEqual(
    expect.arrayContaining([
      { action: 'add', number: 'EP1' },
      { action: 'remove', number: 'EP1' },
      expect.objectContaining({ action: 'rate', number: 'EP1', score: 2 }),
    ])
  );
  expect(result.calls.pages).toContain(4);
});

test('dispatches keyboard shortcuts without running real actions', async ({ page }) => {
  await open_modules(page);
  const result = await page.evaluate(() => {
    const calls = [];
    const original = {
      start_expert_search: navigatorApp.start_expert_search,
      perform_numberlistsearch: navigatorApp.perform_numberlistsearch,
      set_datasource: navigatorApp.set_datasource,
      scroll_smooth: navigatorApp.ui.scroll_smooth,
      open: window.open,
      project_workspace_activate: navigatorApp.projectWorkspace.activate,
      get_datasource_button: navigatorApp.queryBuilderView.get_datasource_button,
      viewport: {
        add: navigatorApp.viewport.document_add_basket,
        remove: navigatorApp.viewport.document_remove_basket,
        rate: navigatorApp.viewport.document_rate,
        next: navigatorApp.viewport.next_item,
        previous: navigatorApp.viewport.previous_item,
      },
    };

    navigatorApp.start_expert_search = () => calls.push('expert');
    navigatorApp.perform_numberlistsearch = () => calls.push('numberlist');
    navigatorApp.set_datasource = (datasource) => calls.push('datasource:' + datasource);
    navigatorApp.ui.scroll_smooth = (target) => calls.push('scroll');
    window.open = (url) => calls.push('open:' + url);
    navigatorApp.projectWorkspace.activate = (tab) => calls.push('tab:' + tab);
    navigatorApp.queryBuilderView.get_datasource_button = () =>
      $('<label for="datasource-ops"></label>');
    navigatorApp.viewport.document_add_basket = () => calls.push('add-basket');
    navigatorApp.viewport.document_remove_basket = () => calls.push('remove-basket');
    navigatorApp.viewport.document_rate = (score, dismiss) => calls.push('rate');
    navigatorApp.viewport.next_item = () => calls.push('next');
    navigatorApp.viewport.previous_item = () => calls.push('previous');

    const key = (keyCode, options = {}) =>
      $.Event('keydown', { which: keyCode, keyCode, ...options });

    $('#query').trigger(key(13, { ctrlKey: true }));
    $('#query').trigger(key(13, { metaKey: true }));
    $('#numberlist').trigger(key(13, { metaKey: true }));
    $('input').first().trigger(key(13, { shiftKey: true }));

    $(document).trigger(key(187));
    $(document).trigger(key(45));
    $(document).trigger(key(189));
    $(document).trigger(key(82));
    $(document).trigger(key(46));
    $(document).trigger(key(68, { ctrlKey: true }));
    $(document).trigger(key(48));
    $(document).trigger(key(68));
    $(document).trigger(key(49));
    $(document).trigger(key(50));
    $(document).trigger(key(51));

    try { $(document).trigger(key(32)); } catch (error) {}
    try { $(document).trigger(key(32, { shiftKey: true })); } catch (error) {}
    try { $(document).trigger(key(34)); } catch (error) {}
    try { $(document).trigger(key(33)); } catch (error) {}
    $(document).trigger(key(39));
    $(document).trigger(key(37));
    $(document).trigger(key(39, { shiftKey: true }));
    $(document).trigger(key(37, { shiftKey: true }));
    $(document).trigger(key(40, { shiftKey: true }));
    $(document).trigger(key(38, { shiftKey: true }));
    $(document).trigger(key(80, { shiftKey: true }));
    $(document).trigger(key(69, { shiftKey: true }));
    $(document).trigger(key(68, { shiftKey: true }));
    $(document).trigger(key(69, { altKey: true, shiftKey: true }));
    $(document).trigger(key(68, { altKey: true, shiftKey: true }));
    $(document).trigger(key(67, { shiftKey: true }));
    $(document).trigger(key(72));

    $(document).trigger(key(67, { ctrlKey: true, shiftKey: true }));
    $(document).trigger(key(88, { ctrlKey: true, shiftKey: true }));
    $(document).trigger(key(78, { ctrlKey: true, shiftKey: true }));
    $(document).trigger(key(82, { ctrlKey: true, shiftKey: true }));
    $(document).trigger(key(69, { ctrlKey: true, shiftKey: true }));
    $(document).trigger(key(68, { ctrlKey: true, shiftKey: true }));
    $(document).trigger(key(85, { ctrlKey: true, shiftKey: true }));
    $(document).trigger(key(84, { ctrlKey: true, shiftKey: true }));

    // Zoomed comfort form shortcuts.
    const textarea = $('<textarea id="zoomed"></textarea>').appendTo('body');
    const regular = $('<input id="regular">').appendTo('body');
    navigatorApp.hotkeys.querybuilder_zoomed_hotkeys(textarea, regular);
    textarea.trigger(key(13, { ctrlKey: true }));
    textarea.trigger(key(13, { shiftKey: true }));

    const clicked = [];
    const anchor = $('<a class="anchor-pdf"></a>').on('click', () => clicked.push('pdf'));
    anchor.appendTo('body');
    navigatorApp.hotkeys.keypress_to_click(
      key(80, { shiftKey: true, preventDefault: () => {} }),
      'a.anchor-pdf'
    );

    navigatorApp.start_expert_search = original.start_expert_search;
    navigatorApp.perform_numberlistsearch = original.perform_numberlistsearch;
    navigatorApp.set_datasource = original.set_datasource;
    navigatorApp.ui.scroll_smooth = original.scroll_smooth;
    window.open = original.open;
    navigatorApp.projectWorkspace.activate = original.project_workspace_activate;
    navigatorApp.queryBuilderView.get_datasource_button = original.get_datasource_button;
    navigatorApp.viewport.document_add_basket = original.viewport.add;
    navigatorApp.viewport.document_remove_basket = original.viewport.remove;
    navigatorApp.viewport.document_rate = original.viewport.rate;
    navigatorApp.viewport.next_item = original.viewport.next;
    navigatorApp.viewport.previous_item = original.viewport.previous;

    return { calls, clicked };
  });

  expect(result.calls).toEqual(
    expect.arrayContaining([
      'expert',
      'numberlist',
      'remove-basket',
      'rate',
      'tab:review',
    ])
  );
  expect(result.calls.some((entry) => entry.startsWith('open:') && entry.includes('/help/hotkeys')))
    .toBeTruthy();
  expect(result.clicked).toBeDefined();
});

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

test('collects result numbers through the crawler panel', async ({ page }) => {
  await page.route(
    (url) => url.pathname.startsWith('/api/ops/published-data/crawl/pub-number'),
    (route) => route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        'ops:world-patent-data': {
          'ops:biblio-search': {
            'ops:search-result': {
              'publication-numbers': ['EP1000000A1', 'EP1000000B1'],
            },
          },
        },
      }),
    })
  );

  await open_modules(page);
  await page.evaluate(() => {
    navigatorApp.queryBuilderView.check_validity = () => true;
    navigatorApp.metadata.set({
      datasource: 'ops',
      query_origin: { expression: 'pn=EP1' },
      query_data: {},
      filter: {},
    });
    navigatorApp.metadata.trigger('metadataview:setup_ui');
    $('#fetch-result-numbers-action').trigger('click');
  });

  await expect(page.locator('#result-content')).toHaveValue(
    'EP1000000A1\nEP1000000B1'
  );

  await page.evaluate(() => {
    navigatorApp.metadata.trigger('metadataview:setup_ui');
    $('#fetch-result-numbers-no-kindcodes-action').trigger('click');
  });
  await expect(page.locator('#result-content')).toHaveValue('EP1000000');

  const messages = await page.evaluate(() => {
    const calls = [];
    const original_notify = navigatorApp.ui.notify;
    const original_message = navigatorApp.ResultNumbersView;
    navigatorApp.ui.notify = (message) => calls.push(message);
    navigatorApp.metadata.set('query_origin', null);
    $('#fetch-result-numbers-action').trigger('click');
    navigatorApp.metadata.set('datasource', 'missing');
    navigatorApp.metadata.set('query_origin', { expression: 'pn=EP1' });
    $('#fetch-result-numbers-action').trigger('click');
    navigatorApp.ui.notify = original_notify;
    return calls;
  });
  expect(messages).toContain('Empty search criteria');
});

test('updates query builder forms and expressions', async ({ page }) => {
  await page.route(
    (url) => url.pathname === '/api/util/query-expression',
    (route) => route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({ expression: 'pn=EP1', filter: '' }),
      headers: {
        'X-PatZilla-Query-Keywords': '["keyword"]',
      },
    })
  );

  await open_modules(page);
  const result = await page.evaluate(async () => {
    const builder = navigatorApp.queryBuilderView;
    const calls = { notify: [], alerts: [] };
    const original = {
      notify: navigatorApp.ui.notify,
      user_alert: navigatorApp.ui.user_alert,
      reset_content: navigatorApp.ui.reset_content,
      perform_numberlist: navigatorApp.perform_numberlistsearch,
      get_datasource: navigatorApp.get_datasource,
      compute_query_expression: builder.compute_query_expression,
    };
    navigatorApp.ui.notify = (message) => calls.notify.push(message);
    navigatorApp.ui.user_alert = (message) => calls.alerts.push(message);
    navigatorApp.ui.reset_content = () => calls.notify.push('reset-content');
    navigatorApp.perform_numberlistsearch = () => calls.notify.push('numberlist-search');
    navigatorApp.get_datasource = () => 'ops';

    const button = builder.get_datasource_button('ops');
    const missing_button = builder.get_datasource_button('missing');
    builder.setup_datasource_button('ops');
    builder.setup_datasource_button('missing');

    $('#query').val('');
    const query_empty = [builder.query_empty(), builder.check_query_empty({ icon: 'x' })];
    $('#numberlist').val('');
    const numberlist_empty = [
      builder.numberlist_empty(),
      builder.check_numberlist_empty({ icon: 'x' }),
    ];
    navigatorApp.metadata.dirty(true);
    const validity = builder.check_validity({ icon: 'x' });
    navigatorApp.metadata.dirty(false);
    $('#query').val('pn=EP1');

    $('#querybuilder-comfort-form').find('input').each(function () {
      if (this.name) this.value = this.name === 'patentnumber' ? 'EP1' : '';
    });
    const entries = builder.get_comfort_form_entries({ skip_empty: true });
    const all_entries = builder.get_comfort_form_entries();
    builder.show_numberlist_normalization_warning(['bad', '<bad>']);
    builder.clear_comfort_form();
    builder.set_comfort_form_data({
      criteria: { patentnumber: 'EP2' },
      modifiers: { fulltext: { description: true } },
    });
    const comfort_data = builder.get_comfort_form_data();
    builder.set_common_form_data({
      modifiers: {
        'full-cycle': true,
        fulltext: { description: true },
      },
      sorting: { field: 'publicationdate', order: 'desc' },
    });
    const common_data = builder.get_common_form_data();
    builder.clear_common_form_data();
    const modifier_container = $('#querybuilder-modifier-elements');
    modifier_container.find('#sort-field-chooser, #sort-order-chooser').remove();
    modifier_container.append(
      '<input id="sort-field-chooser">' +
      '<input id="sort-order-chooser">'
    );
    modifier_container.find('#sort-field-chooser').val('publicationdate');
    modifier_container.find('#sort-order-chooser').data('value', 'desc');
    const original_datasource_info = builder.get_datasource_info;
    builder.get_datasource_info = () => ({ querybuilder: { enable_sorting: true } });
    const sorting = builder.collect_sorting_state_from_ui();
    builder.get_datasource_info = original_datasource_info;
    builder.set_flavor('cql');
    const flavor = builder.get_flavor();
    builder.set_numberlist('EP1,EP2');

    builder.disable_compute_comfort_query = true;
    const disabled = await builder.compute_comfort_query().then(
      () => null,
      () => 'rejected'
    );
    $('#querybuilder-comfort-form').find('input').each(function () {
      if (this.name) this.value = '';
    });
    const empty = await builder.compute_comfort_query().then(
      () => null,
      () => 'rejected'
    );

    $('#querybuilder-comfort-form').find('input').each(function () {
      if (this.name === 'patentnumber') this.value = 'EP3';
    });
    builder.compute_query_expression = () => $.Deferred().resolve(
      { expression: 'pn=EP3', filter: '' },
      '["kw"]'
    ).promise();
    await builder.compute_comfort_query();
    const computed = {
      query: $('#query').val(),
      filter: $('#cql-filter').val(),
      keywords: $('#keywords').val(),
    };
    builder.compute_query_expression = original.compute_query_expression;
    const expression = await builder.compute_query_expression({ criteria: {} });

    builder.compute_query_expression = () => $.Deferred().reject().promise();
    const failed_compute = await builder.compute_comfort_query().then(
      () => null,
      () => 'rejected'
    );

    navigatorApp.ui.notify = original.notify;
    navigatorApp.ui.user_alert = original.user_alert;
    navigatorApp.ui.reset_content = original.reset_content;
    navigatorApp.perform_numberlistsearch = original.perform_numberlist;
    navigatorApp.get_datasource = original.get_datasource;
    return {
      calls,
      button: button.length,
      missing_button: missing_button.length,
      query_empty,
      numberlist_empty,
      validity,
      entries,
      all_entries,
      comfort_data,
      common_data,
      sorting,
      flavor,
      disabled,
      empty,
      failed_compute,
      computed,
      expression,
    };
  });

  expect(result.button).toBe(1);
  expect(result.missing_button).toBe(0);
  expect(result.query_empty).toEqual([true, true]);
  expect(result.numberlist_empty).toEqual([true, true]);
  expect(result.validity).toBeFalsy();
  expect(result.entries.some((entry) => entry.includes('patentnumber') && entry.includes('EP1')))
    .toBeTruthy();
  expect(result.all_entries.length).toBeGreaterThan(result.entries.length);
  expect(result.calls.alerts.some((message) => message.includes('Number normalization removed')))
    .toBeTruthy();
  expect(result.comfort_data.criteria.patentnumber).toBe('EP2');
  expect(result.common_data.modifiers['full-cycle']).toBeTruthy();
  expect(result.sorting).toBeTruthy();
  expect(result.flavor).toBe('cql');
  expect(result.calls.notify).toContain('numberlist-search');
  expect(result.disabled).toBe('rejected');
  expect(result.empty).toBe('rejected');
  expect(result.computed.query).toMatch(/pn=EP[13]/);
  expect(result.computed.keywords.length).toBeGreaterThan(0);
  expect(result.failed_compute).toBe('rejected');
  expect(result.expression.expression).toBe('pn=EP1');
});

test('configures query builder controls for all data source flavors', async ({ page }) => {
  await page.route(
    (url) => url.pathname === '/api/util/query-expression',
    (route) => route.fulfill({ status: 500, body: 'failure' })
  );

  await open_modules(page);
  const result = await page.evaluate(async () => {
    const builder = navigatorApp.queryBuilderView;
    const calls = { notified: [] };
    const original = {
      notify: navigatorApp.ui.notify,
      backend: navigatorApp.ui.propagate_backend_errors,
      datasource_info: builder.get_datasource_info,
      get_datasource: navigatorApp.get_datasource,
      perform_numberlist: navigatorApp.perform_numberlistsearch,
      debug: navigatorApp.options.config.get('debug'),
    };
    navigatorApp.ui.notify = (message) => calls.notified.push(message);
    navigatorApp.ui.propagate_backend_errors = (xhr) => calls.notified.push('backend-error');
    navigatorApp.get_datasource = () => 'ops';
    navigatorApp.perform_numberlistsearch = () => calls.notified.push('numberlist-search');

    const info = (overrides = {}) => ({
      querybuilder: {
        disable_raw_query: false,
        enable_remove_replace_family_members: false,
        enable_remove_family_members: false,
        enable_expand_family_members: false,
        enable_sorting: false,
        enable_separate_filter_expression: false,
        enable_syntax_chooser: false,
        enable_fulltext_modifiers: false,
        extra_fields: [],
        placeholder: {},
        ...overrides,
      },
    });

    builder.get_datasource_info = () => info({ disable_raw_query: true });
    builder.setup_ui_query_textarea();
    const raw_query_hidden = $('#query').is(':hidden');
    builder.get_datasource_info = () => info({ disable_raw_query: false });
    builder.setup_ui_query_textarea();
    navigatorApp.options.config.set('debug', true);
    builder.setup_ui_query_textarea();

    $('#query').val('pn=EP1');
    calls.notified.push('nonempty:' + builder.check_query_empty({ icon: 'x' }));
    builder.get_datasource_info = () => info({
      enable_remove_replace_family_members: true,
      enable_remove_family_members: true,
      enable_expand_family_members: true,
      enable_sorting: true,
      enable_separate_filter_expression: true,
      enable_syntax_chooser: true,
      enable_fulltext_modifiers: true,
      extra_fields: ['pubdate', 'citation'],
      placeholder: { patentnumber: 'single' },
    });
    builder.setup_common_form();
    builder.setup_comfort_form();
    const modifiers = builder.get_form_modifier_elements();
    builder.setup_quick_cql_builder();
    builder.setup_ui_actions();

    builder.get_datasource_info = () => info({
      enable_remove_replace_family_members: true,
      enable_remove_family_members: true,
      enable_expand_family_members: true,
      enable_syntax_chooser: true,
    });
    const more_modifiers = builder.get_form_modifier_elements();

    $('#querybuilder-comfort-form').find('input').each(function () {
      if (this.name === 'patentnumber') this.value = 'EP1';
    });
    builder.set_common_form_data({
      modifiers: {
        'family-remove': true,
        fulltext: { description: true, claims: false },
      },
    });
    builder.set_comfort_form_data({
      criteria: { patentnumber: 'EP2' },
      modifiers: { fulltext: { description: true } },
    });
    builder.set_numberlist('');
    builder.set_numberlist('EP3');

    const history_data = builder.cql_history_chooser_get_data();
    const query_repr = builder.query_model_repr(new Backbone.Model({
      flavor: 'cql',
      datasource: 'ops',
      query_expert: { expression: 'pn=EP1', filter: 'pd=2020' },
      created: '2020-01-01',
      result_count: 1,
    }));
    const history_expression = builder.html_history_expression('pn=EP1');
    const history_labels = builder.html_history_labels({ flavor: 'cql' });
    const history_tag = builder.html_history_tag({ value: 'x' });
    try {
      builder.cql_history_chooser_load_data([{ id: '1', text: 'pn=EP1' }]);
      builder.cql_history_chooser_destroy();
    } catch (error) {
      calls.notified.push('history:' + error.name);
    }

    let expression_error;
    try {
      await builder.compute_query_expression({ criteria: {} });
    } catch (error) {
      expression_error = 'rejected';
    }

    navigatorApp.ui.notify = original.notify;
    navigatorApp.ui.propagate_backend_errors = original.backend;
    builder.get_datasource_info = original.datasource_info;
    navigatorApp.get_datasource = original.get_datasource;
    navigatorApp.perform_numberlistsearch = original.perform_numberlist;
    navigatorApp.options.config.set('debug', original.debug);
    return {
      calls,
      raw_query_hidden,
      modifiers: modifiers.length,
      more_modifiers: more_modifiers.length,
      history_data,
      query_repr,
      history_expression,
      history_labels,
      history_tag,
      expression_error,
    };
  });

  expect(result.raw_query_hidden).toBeTruthy();
  expect(result.modifiers).toBeGreaterThan(0);
  expect(result.more_modifiers).toBeGreaterThanOrEqual(result.modifiers);
  expect(result.history_expression).toContain('pn=EP1');
  expect(result.expression_error).toBe('rejected');
  expect(result.calls.notified).toContain('backend-error');
  expect(result.calls.notified).toContain('numberlist-search');
});

test('runs query builder action buttons and history selection', async ({ page }) => {
  await page.route(
    (url) => url.pathname === '/api/util/numberlist',
    (route) => route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        'numbers-normalized': {
          valid: ['EP1000000A1'],
          invalid: ['bad'],
        },
      }),
    })
  );

  await open_modules(page);
  const result = await page.evaluate(async () => {
    const builder = navigatorApp.queryBuilderView;
    const calls = [];
    const original = {
      notify: navigatorApp.ui.notify,
      user_alert: navigatorApp.ui.user_alert,
      work: navigatorApp.ui.work_in_progress,
      check_validity: builder.check_validity,
      make_opaque: navigatorApp.permalink.make_uri_opaque,
      viewstate: navigatorApp.permalink.query_parameters_viewstate,
      popover: navigatorApp.permalink.popover_show,
      get_data: builder.cql_history_chooser_get_data,
      set_datasource: navigatorApp.set_datasource,
    };
    window.__queryMessages = [];
    navigatorApp.ui.notify = (message) => {
      calls.push({ notify: message });
      window.__queryMessages.push(message);
    };
    navigatorApp.ui.user_alert = (message) => {
      calls.push({ alert: message });
      window.__queryMessages.push(message);
    };
    navigatorApp.ui.work_in_progress = () => calls.push({ action: 'work' });
    builder.check_validity = () => true;
    navigatorApp.permalink.query_parameters_viewstate = () => ({ datasource: 'ops' });
    navigatorApp.permalink.make_uri_opaque = () => $.Deferred().resolve('/opaque').promise();
    navigatorApp.permalink.popover_show = () => calls.push({ action: 'popover' });
    navigatorApp.set_datasource = (datasource) => calls.push({ action: 'datasource', datasource });

    $('body').append(
      '#btn-comfort-display-values,#btn-comfort-clear,#btn-query-clear,' +
      '#btn-query-transform,#btn-query-history,#btn-query-permalink,' +
      '#btn-numberlist-normalize,#btn-numberlist-strip-kindcodes,#btn-ps-export'
        .split(',').map((selector) => selector.substring(1)).map((id) =>
          '<button id="' + id + '"></button>'
        ).join('') +
      '<div id="query-transform-dialog"></div>' +
      '<div id="clipboard-modifier-operator"><input type="radio" checked data-value="OR"></div>' +
      '<button class="btn-clipboard-modifier" data-modifier="pn"></button>' +
      '<div id="cql-history-chooser-container"><div id="cql-history-chooser-select2"></div></div>'
    );

    builder.setup_ui_actions();
    $('#querybuilder-comfort-form').find('input').each(function () {
      if (this.name === 'patentnumber') this.value = 'EP1';
    });
    $('#btn-comfort-display-values').trigger('click');
    $('#btn-comfort-clear').trigger('click');
    $('#query').val('pn=EP1');
    $('#cql-filter').val('pd=2020');
    $('#btn-query-clear').trigger('click');
    $('#btn-query-transform').trigger('click');
    $('#btn-query-history').trigger('click');
    $('#btn-query-permalink').trigger('click');
    $('#numberlist').val('EP1\nEP2');
    $('#clipboard-modifier-operator input').prop('checked', true);
    $('.btn-clipboard-modifier').trigger('click');
    $('#btn-numberlist-strip-kindcodes').trigger('click');
    $('#btn-ps-export').trigger('click');

    $('#numberlist').val('EP1\nbad');
    $('#btn-numberlist-normalize').trigger('click');
    await new Promise((resolve) => setTimeout(resolve, 50));

    const history_id = JSON.stringify({
      flavor: 'cql',
      datasource: 'ops',
      query_expert: { expression: 'pn=EP9', filter: 'pd=2020' },
      query_data: { modifiers: {} },
    });
    builder.cql_history_chooser_get_data = () => $.Deferred().resolve([
      { id: history_id, text: 'pn=EP9' },
    ]).promise();
    await builder.cql_history_chooser_setup();
    $('#cql-history-chooser-select2').trigger({
      type: 'select2:select',
      params: { data: { id: history_id } },
    });
    const selected_query = $('#query').val();

    const comfort_id = JSON.stringify({
      flavor: 'comfort',
      datasource: 'ops',
      query_data: {
        criteria: { patentnumber: 'EP10' },
        modifiers: { fulltext: { description: true } },
      },
      query_expert: {},
    });
    builder.cql_history_chooser_get_data = () => $.Deferred().resolve([
      { id: comfort_id, text: 'EP10' },
    ]).promise();
    await builder.cql_history_chooser_setup();
    $('#cql-history-chooser-select2').trigger({
      type: 'select2:select',
      params: { data: { id: comfort_id } },
    });
    const comfort_value = $('#querybuilder-comfort-form input[name="patentnumber"]').val();

    navigatorApp.ui.notify = original.notify;
    navigatorApp.ui.user_alert = original.user_alert;
    navigatorApp.ui.work_in_progress = original.work;
    builder.check_validity = original.check_validity;
    navigatorApp.permalink.make_uri_opaque = original.make_opaque;
    navigatorApp.permalink.query_parameters_viewstate = original.viewstate;
    navigatorApp.permalink.popover_show = original.popover;
    builder.cql_history_chooser_get_data = original.get_data;
    navigatorApp.set_datasource = original.set_datasource;
    return {
      calls,
      selected_query,
      comfort_value,
      numberlist: $('#numberlist').val(),
      clipboard_query: $('#query').val(),
    };
  });

  expect(result.calls).toEqual(
    expect.arrayContaining([
      { action: 'work' },
      { action: 'popover' },
      { action: 'datasource', datasource: 'ops' },
    ])
  );
  await expect
    .poll(async () => (
      await page.evaluate(() => window.__queryMessages || [])
    ).some((message) => (
      message.includes('normalized') || message.includes('Number normalization removed')
    )))
    .toBeTruthy();
  expect(result.selected_query).toBe('pn=EP9');
  expect(result.comfort_value).toBe('EP10');
  expect(result.numberlist).toContain('EP1000000A1');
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
