// (c) 2014-2026 Andreas Motl <andreas.motl@ip-tools.org>
// Exercise basket collection helpers and list views.
const { test, expect } = require('../../coverage.fixture');
const { open_modules } = require('../support');

test.use({ storageState: { cookies: [], origins: [] } });

function seed_basket(page) {
  return page.evaluate(() => {
    const basket = navigatorApp.basketModel;
    const entries = basket.get('entries');
    entries.reset([
      { number: 'EP1000000A1', score: 2, seen: false, dismiss: false },
      { number: 'US1234567A', score: 1, seen: true, dismiss: false },
      { number: 'DE7654321A1', score: 0, seen: false, dismiss: true },
      { number: undefined, score: 0, seen: false, dismiss: false },
    ]);
    return entries.length;
  });
}

test('filters, exports, and shares basket entries', async ({ page }) => {
  await open_modules(page);
  await seed_basket(page);

  const result = await page.evaluate(async () => {
    const basket = navigatorApp.basketModel;
    const original = {
      project: navigatorApp.project,
      make_uri: navigatorApp.permalink.make_uri,
      make_opaque: navigatorApp.permalink.make_uri_opaque,
      baseurl: navigatorApp.permalink.get_baseurl_patentview,
    };
    navigatorApp.project = new Backbone.Model({ name: 'Project one' });
    navigatorApp.permalink.make_uri = (state) => '/uri?numberlist=' + state.numberlist;
    navigatorApp.permalink.make_uri_opaque = (state, options) =>
      $.Deferred().resolve('/opaque?ttl=' + options.ttl).promise();
    navigatorApp.permalink.get_baseurl_patentview = () => '/patentview';

    $('#basket-mail-template').remove();
    $('body').append(
      '<script type="text/template" id="basket-mail-template">' +
        '<%= subject %>|<%= basket_plain %>|<%= basket_csv %>|' +
        '<%= basket_stars %>|<%= url %>' +
      '</script>'
    );

    const values = {
      all: basket.get_entries().map((entry) => entry.get('number')),
      unseen: basket.get_entries({ seen: false }).map((entry) => entry.get('number')),
      seen: basket.get_entries({ seen: true }).map((entry) => entry.get('number')),
      not_dismissed: basket.get_entries({ dismiss: false })
        .map((entry) => entry.get('number')),
      dismissed: basket.get_entries({ dismiss: true })
        .map((entry) => entry.get('number')),
      numbers: basket.get_numbers(),
      numbers_honor: basket.get_numbers({ honor_dismiss: true }),
      empty: basket.empty(),
      csv: basket.csv_list(),
      records: basket.get_records({ seen: false }),
      stars: basket.unicode_stars_list_email(),
      by_number: basket.get_entry_by_number('EP1000000A1').get('number'),
      missing: basket.get_entry_by_number('missing'),
      exists: [basket.exists('EP1000000A1'), basket.exists('missing')],
      view_state: basket.get_view_state({ extra: true }),
      share: basket.share_email_params(),
      numberlist_url: basket.get_numberlist_url(),
      liveview_url: await basket.get_numberlist_url_liveview(60),
    };

    basket.get('entries').reset();
    values.empty_numberlist_url = basket.get_numberlist_url();
    values.empty_liveview_url = basket.get_numberlist_url_liveview(60);

    navigatorApp.project = original.project;
    navigatorApp.permalink.make_uri = original.make_uri;
    navigatorApp.permalink.make_uri_opaque = original.make_opaque;
    navigatorApp.permalink.get_baseurl_patentview = original.baseurl;
    $('#basket-mail-template').remove();

    return values;
  });

  expect(result.all).toEqual(['EP1000000A1', 'US1234567A', 'DE7654321A1']);
  expect(result.unseen).toEqual(['EP1000000A1', 'DE7654321A1']);
  expect(result.seen).toEqual(['US1234567A']);
  expect(result.not_dismissed).toEqual(['EP1000000A1', 'US1234567A']);
  expect(result.dismissed).toEqual(['DE7654321A1']);
  expect(result.numbers).toEqual(['EP1000000A1', 'DE7654321A1']);
  expect(result.numbers_honor).toEqual(['EP1000000A1']);
  expect(result.empty).toBeFalsy();
  expect(result.csv).toHaveLength(2);
  expect(result.records[0].url).toContain('/patentview/view/pn/EP1000000A1');
  expect(result.stars[0]).toContain('EP1000000A1');
  expect(result.by_number).toBe('EP1000000A1');
  expect(result.missing).toBeUndefined();
  expect(result.exists).toEqual([true, false]);
  expect(result.view_state.extra).toBeTruthy();
  expect(result.share.subject).toContain('Shared');
  expect(result.share.body).toContain('|');
  expect(result.numberlist_url).toContain('/uri?numberlist=');
  expect(result.liveview_url).toContain('/opaque?ttl=60');
  expect(result.empty_numberlist_url).toBeUndefined();
  expect(result.empty_liveview_url).toBeUndefined();
});

test('initializes baskets from query parameters and runs review', async ({ page }) => {
  await open_modules(page);
  const result = await page.evaluate(async () => {
    const basket = navigatorApp.basketModel;
    const config = navigatorApp.options.config;
    const calls = [];
    const original = {
      numberlist: config.get('numberlist'),
      context: config.get('context'),
      save: basket.save,
      fetch: basket.fetch_entries,
      add: basket.add,
      set_datasource: navigatorApp.set_datasource,
      populate: navigatorApp.populate_metadata,
      listsearch: navigatorApp.perform_listsearch,
    };

    config.set('numberlist', null);
    config.set('context', 'viewer');
    const empty = await basket.init_from_query();
    config.set('numberlist', 'EP1,EP2');
    config.set('context', 'regular');
    const regular = await basket.init_from_query();

    basket.save = (attributes, options) => {
      calls.push({ action: 'save', attributes });
      options.success();
      return $.Deferred().resolve().promise();
    };
    basket.fetch_entries = () => $.Deferred().resolve().promise();
    basket.add = (number) => {
      calls.push({ action: 'add', number });
      return $.Deferred().resolve().promise();
    };
    config.set('numberlist', 'EP1%2CEP2');
    config.set('context', 'viewer');
    const viewer = await basket.init_from_query();

    basket.save = (attributes, options) => {
      options.error();
      return $.Deferred().reject().promise();
    };
    const failed = await basket.init_from_query();

    const review_basket = new (basket.constructor)({ id: 'review-basket' });
    review_basket.get('entries').reset([
      { number: 'EP1', seen: false },
      { number: 'EP2', seen: false },
    ]);
    navigatorApp.set_datasource = (datasource) => calls.push({ action: 'datasource', datasource });
    navigatorApp.populate_metadata = () => calls.push({ action: 'populate' });
    navigatorApp.perform_listsearch = (...args) => calls.push({ action: 'listsearch', args });
    review_basket.review({ flavor: 'cql' });

    config.set('numberlist', original.numberlist);
    config.set('context', original.context);
    basket.save = original.save;
    basket.fetch_entries = original.fetch;
    basket.add = original.add;
    navigatorApp.set_datasource = original.set_datasource;
    navigatorApp.populate_metadata = original.populate;
    navigatorApp.perform_listsearch = original.listsearch;

    return { calls, empty, regular, viewer, failed };
  });

  expect(result.empty).toBeUndefined();
  expect(result.regular).toBeUndefined();
  expect(result.viewer).toBeUndefined();
  expect(result.failed).toBeUndefined();
  expect(result.calls).toEqual(
    expect.arrayContaining([
      { action: 'save', attributes: { entries: [] } },
      { action: 'add', number: 'EP1' },
      { action: 'add', number: 'EP2' },
      { action: 'datasource', datasource: 'review' },
      { action: 'populate' },
      expect.objectContaining({ action: 'listsearch' }),
    ])
  );
});

test('updates basket views, editor, and ship submission', async ({ page }) => {
  await open_modules(page);
  await seed_basket(page);

  const result = await page.evaluate(() => {
    const view = navigatorApp.basketView;
    const calls = [];
    const original = {
      ship_url: navigatorApp.options.config.get('ship-url'),
      ship_param: navigatorApp.options.config.get('ship-param'),
      ship_frame: navigatorApp.options.config.get('ship-frame'),
      submit: HTMLFormElement.prototype.submit,
      premium: view.future_premium_feature,
      ship: view.submit_to_ship,
    };

    navigatorApp.options.config.set('ship-url', '/api/ship');
    navigatorApp.options.config.set('ship-param', 'payload');
    navigatorApp.options.config.set('ship-frame', 'ship-target');
    HTMLFormElement.prototype.submit = function () {
      calls.push({
        action: 'submit',
        payload: $(this).find('input[name="payload"]').val(),
        target: $(this).attr('target'),
      });
    };
    view.submit_to_ship();

    view.check_empty();
    view.future_premium_feature = () => calls.push({ action: 'premium' });
    $('body').append('<button id="basket-import-button"></button>');
    $('#basket-import-button').trigger('click');
    view.setup_ui();
    $('#basket-import-button').trigger('click');
    $('#basket-submit-button').trigger('click');
    view.dispose_editor();
    view.editorView = undefined;
    view.editorRegion = undefined;
    view.setup_editor();
    view.update_editor();
    view.prepare_editor();
    view.scroll_to_entry('EP1000000A1');
    view.dispose_editor();

    navigatorApp.options.config.set('ship-url', original.ship_url);
    navigatorApp.options.config.set('ship-param', original.ship_param);
    navigatorApp.options.config.set('ship-frame', original.ship_frame);
    HTMLFormElement.prototype.submit = original.submit;
    view.future_premium_feature = original.premium;
    view.submit_to_ship = original.ship;

    return calls;
  });

  expect(result).toEqual(
    expect.arrayContaining([
      expect.objectContaining({
        action: 'submit',
        payload: 'EP1000000A1\nDE7654321A1',
        target: 'ship-target',
      }),
      { action: 'premium' },
    ])
  );
});
