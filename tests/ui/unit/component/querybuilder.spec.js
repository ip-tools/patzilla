// (c) 2014-2026 Andreas Motl <andreas.motl@ip-tools.org>
// Exercise query builder forms and actions.
const { test, expect } = require('../../coverage.fixture');
const { open_modules } = require('../support');

test.use({ storageState: { cookies: [], origins: [] } });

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
