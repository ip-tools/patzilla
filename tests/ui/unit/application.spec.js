// (c) 2014-2026 Andreas Motl <andreas.motl@ip-tools.org>
// Exercise navigator application helpers without navigating every UI flow.
const { test, expect } = require('../coverage.fixture');
const { open_modules } = require('./support');

test.use({ storageState: { cookies: [], origins: [] } });

test('handles data source, query, and metadata helpers', async ({ page }) => {
  await open_modules(page);
  const result = await page.evaluate(() => {
    const app = navigatorApp;
    const config = app.options.config;
    const calls = [];
    const original_set_datasource = app.set_datasource;
    const original_perform_search = app.perform_search;
    const original_get_common_form_data = app.queryBuilderView.get_common_form_data;

    app.set_datasource = (datasource) => calls.push(datasource);
    config.set('datasource', null);
    app.options.theme.set('ui.datasource_preferred', 'ops');
    app.bootstrap_datasource();

    config.set('datasource', null);
    app.options.theme.set('ui.datasource_preferred', 'missing');
    app.bootstrap_datasource();

    config.set('datasource', 'ifi');
    app.bootstrap_datasource();

    const builder_calls = [];
    app.queryBuilderView.setup_datasource_button = (datasource) => builder_calls.push(datasource);
    app.queryBuilderView.setup_cql_field_chooser = () => builder_calls.push('field-chooser');
    app.queryBuilderView.setup_common_form = () => builder_calls.push('common-form');
    app.queryBuilderView.setup_comfort_form = () => builder_calls.push('comfort-form');
    app.set_datasource = original_set_datasource;
    app.set_datasource('ifi');

    $('#query').val('pn=EP1');
    $('#cql-filter').val('publicationdate=2020');
    const query = app.get_query();

    app.disable_reviewmode();
    const reviewmode = app.metadata.get('reviewmode');

    app.queryBuilderView.get_common_form_data = () => ({ datasource: 'ops' });
    app.populate_metadata();
    const query_data = app.metadata.get('query_data');

    const search_calls = [];
    app.perform_search = (options) => search_calls.push(options);
    app.start_search({ flavor: 'cql' });
    app.queryBuilderView.get_common_form_data = () => ({ format: 'cql' });
    app.start_expert_search();

    app.metadata.set('page_size', 25);
    const ranges = {
      default: app.compute_range(),
      custom: app.compute_range({ range: '20-30' }),
    };

    const numberlists = {
      plain: app.parse_numberlist('EP1, EP2\n# comment\n// ignored\n'),
      fielded: app.parse_numberlist('pn=EP1,EP2'),
      empty: app.parse_numberlist(''),
    };

    app.perform_search = (options) => search_calls.push({ send: options });
    app.send_query('pn=EP2', { flavor: 'cql' });

    app.get_datasource = () => 'ops';
    const datasource = {
      has_ops: app.has_datasource('ops'),
      has_missing: app.has_datasource('missing'),
      current: app.current_datasource_info(),
    };

    app.set_datasource = original_set_datasource;
    app.perform_search = original_perform_search;
    app.queryBuilderView.get_common_form_data = original_get_common_form_data;
    return {
      calls,
      builder_calls,
      query,
      reviewmode,
      query_data,
      search_calls,
      ranges,
      numberlists,
      datasource,
    };
  });

  expect(result.calls).toEqual(['ops', 'ops', 'ifi']);
  expect(result.builder_calls).toEqual([
    'ificlaims',
    'field-chooser',
    'common-form',
    'comfort-form',
  ]);
  expect(result.query).toEqual({
    expression: 'pn=EP1',
    filter: 'publicationdate=2020',
  });
  expect(result.reviewmode).toBeFalsy();
  expect(result.query_data).toEqual({ datasource: 'ops' });
  expect(result.search_calls[0].flavor).toBe('cql');
  expect(result.search_calls[1].query_data).toEqual({ format: 'cql' });
  expect(result.ranges).toEqual({ default: '1-25', custom: '20-30' });
  expect(result.numberlists.plain.data).toEqual(['EP1', 'EP2']);
  expect(result.numberlists.fielded).toEqual({ data: ['EP1', 'EP2'], fieldname: 'pn' });
  expect(result.numberlists.empty).toBeUndefined();
  expect(result.datasource.has_ops).toBeTruthy();
  expect(result.datasource.has_missing).toBeFalsy();
  expect(result.datasource.current).toBeTruthy();
});

test('exercises search dispatch and generic search callbacks', async ({ page }) => {
  await open_modules(page);
  const result = await page.evaluate(async () => {
    const app = navigatorApp;
    const calls = { alerts: [], notify: [], searches: [] };
    const originals = {
      get_query: app.get_query,
      get_datasource: app.get_datasource,
      perform_listsearch: app.perform_listsearch,
      generic_search: app.generic_search,
      propagate_message: app.propagate_datasource_message,
      ui_no_results: app.ui.no_results_alert,
      ui_user_alert: app.ui.user_alert,
      ui_notify: app.ui.notify,
      search_perform: app.search.perform,
      basket_review: app.basketModel.review,
    };

    app.get_query = () => ({ expression: 'pn=EP1', filter: '' });
    app.get_datasource = () => 'ops';
    app.ui.no_results_alert = (info) => calls.alerts.push({ type: 'no-results', info });
    app.ui.user_alert = (message) => calls.alerts.push({ type: 'user', message });
    app.ui.notify = (message) => calls.notify.push(message);
    const original_trigger = app.trigger;
    app.trigger = () => {};

    const resolved = (value) => ({
      then: (callback) => {
        callback(value);
        return { fail: () => {} };
      },
      fail: () => {},
    });
    const rejected = (value) => ({
      then: () => ({ fail: (callback) => callback(value) }),
      fail: (callback) => {
        callback(value);
      },
    });

    // Review mode bypasses the regular search.
    app.basketModel.review = (options) => calls.searches.push({ review: options });
    app.perform_search({ reviewmode: true });
    app.metadata.set('reviewmode', false);

    // Empty query does not dispatch a request.
    app.get_query = () => ({ expression: '', filter: '' });
    app.perform_search({});

    // OPS success, zero results, and too many hits.
    app.get_query = () => ({ expression: 'pn=EP1', filter: '' });
    app.metadata.set('maximum_results', 1000);
    app.search.perform = () => resolved();
    app.metadata.set('result_count', 0);
    app.perform_search({ flavor: 'cql' });

    const original_reset = app.metadata.resetSomeDefaults;
    app.metadata.resetSomeDefaults = () => {};
    app.metadata.set('result_count', 2000);
    app.perform_search({});
    app.metadata.resetSomeDefaults = original_reset;

    // OPS failure with and without a 404 status.
    app.search.perform = () => rejected({ status: 404 });
    app.perform_search({});
    app.search.perform = () => rejected({ status: 500 });
    app.perform_search({});

    // Generic data source dispatch.
    app.options.config.get('datasources').test = {
      adapter: { search: function () {} },
    };
    app.get_datasource = () => 'test';
    app.generic_search = (info, options) => {
      calls.searches.push({ generic: info.query, options });
      return 'generic';
    };
    app.perform_search({ flavor: 'cql' });

    // Google dispatch.
    const { GooglePatentSearch } = window.__webpackRequire(
      '../../../patzilla-ui/access/google.js'
    );
    const original_google_search = GooglePatentSearch.prototype.search;
    GooglePatentSearch.prototype.search = function (info, query, options) {
      calls.searches.push({ google: query, options });
    };
    app.get_datasource = () => 'google';
    app.perform_search({});
    GooglePatentSearch.prototype.search = original_google_search;

    // Unknown data source.
    app.get_datasource = () => 'unknown';
    app.perform_search({});

    // Generic search success and failure paths.
    const engine = {
      keywords: ['keyword'],
      perform: () => resolved({
        meta: { navigator: { max_hits: 10, count_total: 2, limit: 10 } },
        details: ['EP1', 'EP2'],
      }),
    };
    app.perform_listsearch = () => ({
      always: (callback) => {
        calls.listsearch_always = true;
        callback();
      },
    });
    app.propagate_datasource_message = (response) => calls.searches.push({ message: response });
    originals.generic_search.call(
      app,
      { datasource: 'test', query: { expression: 'x' }, engine },
      {}
    );

    originals.generic_search.call(
      app,
      {
        datasource: 'test',
        query: { expression: 'x' },
        engine: { perform: () => rejected({ status: 404 }) },
      },
      {}
    );

    originals.generic_search.call(
      app,
      {
        datasource: 'test',
        query: { expression: 'x' },
        engine: { perform: () => rejected({ status: 500 }) },
      },
      {}
    );

    app.get_query = originals.get_query;
    app.get_datasource = originals.get_datasource;
    app.perform_listsearch = originals.perform_listsearch;
    app.generic_search = originals.generic_search;
    app.propagate_datasource_message = originals.propagate_message;
    app.ui.no_results_alert = originals.ui_no_results;
    app.ui.user_alert = originals.ui_user_alert;
    app.ui.notify = originals.ui_notify;
    app.search.perform = originals.search_perform;
    app.basketModel.review = originals.basket_review;
    app.trigger = original_trigger;

    return { calls, metadata_keywords: app.metadata.get('keywords') };
  });

  expect(result.calls.searches.some((entry) => entry.review)).toBeTruthy();
  expect(result.calls.alerts.filter((entry) => entry.type === 'no-results').length)
    .toBeGreaterThanOrEqual(1);
  expect(result.calls.notify.some((message) => message.includes('unknown'))).toBeTruthy();
  expect(result.calls.searches.some((entry) => entry.generic)).toBeTruthy();
  expect(result.calls.searches.some((entry) => entry.google)).toBeTruthy();
  expect(result.calls.listsearch_always).toBeTruthy();
  expect(result.metadata_keywords).toEqual(['keyword']);
});

test('reports list search detail failures before completing results', async ({ page }) => {
  await open_modules(page);
  const result = await page.evaluate(async () => {
    const app = navigatorApp;
    const events = [];
    const originals = {
      ui: {
        indicate_activity: app.ui.indicate_activity,
        reset_content: app.ui.reset_content,
        no_results_alert: app.ui.no_results_alert,
        user_alert: app.ui.user_alert,
      },
      documents: app.documents,
      results: app.results,
      search: app.search,
      comparator: app.documents_apply_comparator,
      placeholders: app.documents_add_placeholders,
      current_datasource_info: app.current_datasource_info,
    };

    app.ui.indicate_activity = () => {};
    app.ui.reset_content = () => {};
    app.ui.no_results_alert = () => {};
    app.ui.user_alert = () => {};
    app.current_datasource_info = () => ({ adapter: { entry: true } });
    app.documents = new Backbone.Collection();
    app.documents.get_document_numbers = () => [];
    app.documents.get_placeholder_document_numbers = () => [];
    app.results = {
      reset: () => {},
      set_reference_document_numbers: () => {},
      set_placeholder_document_numbers: () => {},
    };
    app.documents_apply_comparator = () => {};
    app.documents_add_placeholders = () => {};

    const on_failure = (search_info, xhr) => {
      events.push({ event: 'failure', search_info, status: xhr.status });
    };
    const on_ready = (search_info) => {
      events.push({ event: 'ready', search_info });
    };
    app.on('search:failure', on_failure);
    app.on('results:ready', on_ready);

    let request = $.Deferred();
    app.search = {
      perform: () => request,
    };
    const failed_search = {};
    app.perform_listsearch({}, { expression: 'x' }, ['EP1'], 1, 'pn', 'OR', failed_search);
    request.reject({ status: 503 });

    request = $.Deferred();
    const empty_search = {};
    app.perform_listsearch({}, { expression: 'x' }, ['EP1'], 1, 'pn', 'OR', empty_search);
    request.reject({ status: 404 });

    await new Promise((resolve) => setTimeout(resolve, 0));

    app.off('search:failure', on_failure);
    app.off('results:ready', on_ready);
    app.results = originals.results;
    app.documents = originals.documents;
    app.search = originals.search;
    app.documents_apply_comparator = originals.comparator;
    app.documents_add_placeholders = originals.placeholders;
    app.current_datasource_info = originals.current_datasource_info;
    app.ui.indicate_activity = originals.ui.indicate_activity;
    app.ui.reset_content = originals.ui.reset_content;
    app.ui.no_results_alert = originals.ui.no_results_alert;
    app.ui.user_alert = originals.ui.user_alert;

    return events.map((entry) => ({
      event: entry.event,
      status: entry.status,
      is_failed: entry.search_info === failed_search,
      is_empty: entry.search_info === empty_search,
    }));
  });

  expect(result).toEqual([
    { event: 'failure', status: 503, is_failed: true, is_empty: false },
    { event: 'ready', status: undefined, is_failed: true, is_empty: false },
    { event: 'ready', status: undefined, is_failed: false, is_empty: true },
  ]);
});

test('exercises list search slicing and empty result paths', async ({ page }) => {
  await open_modules(page);
  const result = await page.evaluate(async () => {
    const app = navigatorApp;
    const calls = { alerts: [], notify: [], searches: [], results: [] };
    const originals = {
      ui: {
        indicate_activity: app.ui.indicate_activity,
        reset_content: app.ui.reset_content,
        no_results_alert: app.ui.no_results_alert,
        user_alert: app.ui.user_alert,
      },
      documents: app.documents,
      results: app.results,
      search: app.search,
      comparator: app.documents_apply_comparator,
      placeholders: app.documents_add_placeholders,
      current_datasource_info: app.current_datasource_info,
      get_datasource: app.get_datasource,
    };

    app.ui.indicate_activity = () => {};
    app.ui.reset_content = () => {};
    app.ui.no_results_alert = (info) => calls.alerts.push(info);
    app.ui.user_alert = (message) => calls.notify.push(message);
    app.get_datasource = () => 'ops';
    app.current_datasource_info = () => ({ adapter: { entry: true } });
    app.documents = new Backbone.Collection();
    app.documents.get_document_numbers = () => ['EP1'];
    app.documents.get_placeholder_document_numbers = () => [];
    app.results = {
      reset: (entries) => calls.results.push(entries),
      set_reference_document_numbers: () => {},
      set_placeholder_document_numbers: () => {},
    };
    app.documents_apply_comparator = () => {};
    app.documents_add_placeholders = () => {};
    const deferred = $.Deferred();
    app.search = {
      perform: (documents, metadata, query, range, options) => {
        calls.searches.push({ query, range, options });
        return deferred;
      },
    };

    app.perform_listsearch({}, undefined, [], 0, 'pn', 'OR');
    app.perform_listsearch({ remote_limit: 10 }, { expression: 'x' }, ['EP1', 'EP2'], 10, 'pn', 'OR');
    deferred.resolve();
    app.perform_listsearch({ range: '20-30' }, { expression: 'x' }, ['EP1'], 20, 'pn', 'OR');
    deferred.resolve();
    app.perform_listsearch({}, { expression: 'x' }, [{ publication_number: 'EP1' }], 1, 'pn', 'OR');
    deferred.resolve();

    app.current_datasource_info = () => undefined;
    app.perform_listsearch({}, { expression: 'x' }, ['EP1'], 1, 'pn', 'OR');
    deferred.resolve();

    await new Promise((resolve) => setTimeout(resolve, 50));

    app.results = originals.results;
    app.documents = originals.documents;
    app.search = originals.search;
    app.documents_apply_comparator = originals.comparator;
    app.documents_add_placeholders = originals.placeholders;
    app.current_datasource_info = originals.current_datasource_info;
    app.get_datasource = originals.get_datasource;
    app.ui.indicate_activity = originals.ui.indicate_activity;
    app.ui.reset_content = originals.ui.reset_content;
    app.ui.no_results_alert = originals.ui.no_results_alert;
    app.ui.user_alert = originals.ui.user_alert;

    return { calls };
  });

  expect(result.calls.alerts.length).toBe(1);
  expect(result.calls.searches).toHaveLength(3);
  expect(result.calls.searches[0].range).toBe('1-10');
  expect(result.calls.results.length).toBeGreaterThanOrEqual(2);
});

test('orders documents and adds placeholders for missing results', async ({ page }) => {
  await open_modules(page);
  const result = await page.evaluate(() => {
    const app = navigatorApp;
    const originals = {
      documents: app.documents,
    };
    const document = (country, number, kind, full_cycle = []) => {
      const model = new Backbone.Model({
        '@country': country,
        '@doc-number': number,
        '@kind': kind,
      });
      model.get_full_cycle_numbers = () => full_cycle;
      model.get_patent_number = () => country + number + kind;
      return model;
    };

    app.documents = new Backbone.Collection([
      document('EP', '1', 'A1'),
      document('US', '2', 'B2', ['WO3A1']),
    ]);
    app.documents_apply_comparator(['EP1A1', 'US2B2', 'WO3A1']);
    const comparator = app.documents.comparator;
    const indices = {
      full: comparator(document('EP', '1', 'A1')),
      short: comparator(document('US', '2', 'B2')),
      unknown: comparator(document('DE', '9', 'A1')),
    };

    app.options.config.get('system').datasource.ificlaims = { details_enabled: false };
    app.documents = new Backbone.Collection([
      document('EP', '1', 'A1'),
      document('US', '2', 'B2', ['WO3A1']),
    ]);
    app.documents_apply_comparator(['EP1A1', 'US2B2', 'WO2020A1', 'WO3A1']);
    app.documents_add_placeholders(['EP1A1', 'US2B2', 'WO2020A1', 'WO3A1']);
    const placeholders = app.documents.filter((model) => model.get('__type__') === 'ops-placeholder');
    const placeholder_numbers = placeholders.map((model) => model.get_patent_number());

    // No missing entries leaves the collection untouched.
    app.documents = new Backbone.Collection([document('EP', '1', 'A1')]);
    app.documents_add_placeholders(['EP1A1']);
    const after_present = app.documents.length;

    app.documents = originals.documents;
    return { indices, placeholder_numbers, after_present };
  });

  expect(result.indices.full).toBe(0);
  expect(result.indices.short).toBe(1);
  expect(result.indices.unknown).toBeUndefined();
  expect(result.placeholder_numbers).toContain('WO2020A1');
  expect(result.placeholder_numbers).toContain('WO3A1');
  expect(result.after_present).toBe(1);
});

test('propagates curated data source messages', async ({ page }) => {
  await open_modules(page);
  const result = await page.evaluate(() => {
    const app = navigatorApp;
    const alerts = [];
    const pages = [];
    const original_alert = app.ui.user_alert;
    const original_get_max = app.paginationViewBottom.get_max_page;
    const original_set_page = app.paginationViewBottom.set_page;
    app.ui.user_alert = (message, kind) => alerts.push({ message, kind });
    app.paginationViewBottom.get_max_page = () => 5;
    app.paginationViewBottom.set_page = (page) => pages.push(page);

    const family_response = (removed) => ({
      navigator: { family_members: { removed: [] } },
      meta: {
        navigator: {
          postprocess: {
            action: 'feature_family_remove',
            info: { removed },
          },
          offset: 0,
          limit: 10,
          count_page: 10,
          count_total: 100,
        },
        upstream: { name: 'OPS' },
      },
    });

    app.propagate_datasource_message(family_response(2));
    app.propagate_datasource_message(family_response(0));
    $('body').append('<button id="next-page-with-results-button"></button>');
    app.propagate_datasource_message(family_response(1), {
      local_hits: 0,
      local_limit: 10,
      range_end: 10,
      remote_limit: 10,
    });
    app.propagate_datasource_message({ navigator: { user_info: { message: 'info', kind: 'warning' } } });
    app.propagate_datasource_message({ navigator: { user_info: 'plain' } });
    app.propagate_datasource_message({ message: 'generic message' });
    app.propagate_datasource_message({
      meta: {
        navigator: { count_total: 200, max_hits: 100 },
        upstream: { name: 'OPS' },
      },
    });

    $('#next-page-with-results-button').trigger('click');

    app.ui.user_alert = original_alert;
    app.paginationViewBottom.get_max_page = original_get_max;
    app.paginationViewBottom.set_page = original_set_page;
    return { alerts, pages };
  });

  expect(result.alerts.length).toBeGreaterThanOrEqual(6);
  expect(result.alerts.some((entry) => entry.message.includes('family members'))).toBeTruthy();
  expect(result.alerts.some((entry) => entry.message.includes('200'))).toBeTruthy();
  expect(result.pages.length).toBeGreaterThanOrEqual(1);
});

test('handles ratings, collection actions, and shutdown', async ({ page }) => {
  await open_modules(page);
  const result = await page.evaluate(async () => {
    const app = navigatorApp;
    const calls = { notify: [], scrolls: [], errors: [] };
    const original_basket = app.basketModel;
    const original_view = app.basketView;
    const original_ui = app.ui;
    const original_project = app.project;
    const original_projects = app.projects;
    const original_comments = app.comments;
    const original_chooser = app.projectChooserView;

    app.ui = {
      notify: (message, options) => calls.notify.push({ message, options }),
      confirm: () => $.Deferred().resolve().promise(),
      user_alert: () => {},
    };
    const entry = new Backbone.Model({ seen: false, score: 0, dismiss: false });
    const basket = {
      add: (number) => {
        const deferred = $.Deferred();
        if (number === 'fail') {
          deferred.reject(new Error('add failed'));
        } else {
          deferred.resolve(entry);
        }
        return deferred.promise();
      },
      add_multi: (numbers) => {
        const deferred = $.Deferred();
        if (numbers[0] === 'fail') {
          deferred.reject(new Error('bulk failed'));
        } else {
          deferred.resolve(numbers);
        }
        return deferred.promise();
      },
      remove: (number) => {
        const deferred = $.Deferred();
        if (number === 'fail') {
          deferred.reject(new Error('remove failed'));
        } else {
          deferred.resolve();
        }
        return deferred.promise();
      },
      persist_entry: (item) => {
        const deferred = $.Deferred();
        if (item.get('score') === 99) {
          deferred.reject(new Error('persist failed'));
        } else {
          deferred.resolve();
        }
        return deferred.promise();
      },
      trigger_safely: () => {},
      exists: (number) => number === 'exists',
      get_entry_by_number: () => new Backbone.Model({ seen: true }),
      invalidate_cache: () => calls.errors.push('invalidated'),
      destroy: () => calls.errors.push('destroyed'),
    };
    app.basketModel = basket;
    app.basketView = { scroll_to_entry: (number) => calls.scrolls.push(number), render: () => {} };
    app.basket_bind_actions = () => {};

    await app.document_rate(null);
    await app.document_rate('EP1', 1, false);
    await app.document_rate('EP1', 99, false);
    await app.add_to_basket('EP1');
    await app.add_to_basket(['EP1', 'EP2']);
    await app.add_to_basket('fail');
    await app.add_to_basket(['fail']);
    await app.remove_from_basket('EP1');
    await app.remove_from_basket('fail');

    const seen_twice = app.document_seen_twice('exists');
    app.basketModel = undefined;
    let missing_basket = false;
    try {
      app.document_seen_twice('EP1');
    } catch (error) {
      missing_basket = true;
    }
    app.document_mark_seen(null);
    let mark_missing_basket = false;
    try {
      app.document_mark_seen('EP1');
    } catch (error) {
      mark_missing_basket = true;
    }

    app.basketModel = basket;
    basket.exists = () => false;
    await app.document_mark_seen('EP1');

    app.project = new Backbone.Model({ name: 'project' });
    app.projects = { reset: () => calls.errors.push('projects-reset') };
    app.comments = { store: { set: () => calls.errors.push('comments-reset') } };
    app.projectChooserView = { clear: () => calls.errors.push('chooser-cleared') };
    app.shutdown_gui();
    app.project_deactivate();
    app.project_reload = app.project_reload;
    app.project = original_project;
    app.projects = original_projects;
    app.comments = original_comments;
    app.projectChooserView = original_chooser;
    app.basketModel = original_basket;
    app.basketView = original_view;
    app.ui = original_ui;

    return {
      calls,
      seen_twice,
      missing_basket,
      mark_missing_basket,
    };
  });

  expect(result.calls.scrolls).toContain('EP1');
  expect(result.calls.notify.some((entry) => entry.message.includes('rating'))).toBeTruthy();
  expect(result.calls.notify.some((entry) => entry.message.includes('document'))).toBeTruthy();
  expect(result.calls.notify.some((entry) => entry.message.includes('remove'))).toBeTruthy();
  expect(result.seen_twice).toBeTruthy();
  expect(result.missing_basket).toBeTruthy();
  expect(result.mark_missing_basket).toBeTruthy();
  expect(result.calls.errors).toEqual(
    expect.arrayContaining(['invalidated', 'destroyed', 'projects-reset', 'comments-reset', 'chooser-cleared'])
  );
});
