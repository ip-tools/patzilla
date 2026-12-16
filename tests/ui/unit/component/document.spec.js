// (c) 2014-2026 Andreas Motl <andreas.motl@ip-tools.org>
// Exercise document controllers and views.
const { test, expect } = require('../../coverage.fixture');
const { open_modules } = require('../support');

test.use({ storageState: { cookies: [], origins: [] } });

test('resolves fulltext providers for each configured data source', async ({ page }) => {
  await open_modules(page);
  const result = await page.evaluate(async () => {
    const details = navigatorApp.document_details;
    const system = navigatorApp.options.config.get('system');
    const original = {
      datasources: system.datasources,
      datasource: system.datasource,
      notify: navigatorApp.ui.notify,
    };
    const notify = [];
    navigatorApp.ui.notify = (message) => notify.push(message);

    const document = {
      get: (name) => (name === '@country' ? 'EP' : undefined),
      get_publication_number: (format) => 'EP1000000A1',
    };

    const names = ['ops', 'espacenet', 'depatisconnect', 'ificlaims'];
    const providers = {};
    system.datasources = names;
    system.datasource = {};
    names.forEach(function (name) {
      names.forEach(function (other) {
        system.datasource[other] = {
          fulltext_enabled: other === name,
          fulltext_countries: ['EP'],
        };
      });
      providers[name] = details.get_fulltext(document).get_datasource_label();
    });

    names.forEach(function (name) {
      system.datasource[name].fulltext_enabled = false;
    });
    const unsupported = details.get_fulltext(document);

    system.datasource.ops.fulltext_enabled = true;
    system.datasource.ops.fulltext_countries = ['US'];
    const no_country = details.get_fulltext(document);

    details.get_fulltext = () => ({
      get_description: () => $.Deferred().resolve('description').promise(),
      get_claims: () => $.Deferred().resolve('claims').promise(),
    });
    const details_values = {
      description: await details.get_fulltext_details('description', document),
      claims: await details.get_fulltext_details('claims', document),
      unknown: await details.get_fulltext_details('unknown', document),
    };
    details.get_fulltext = () => undefined;
    const no_fulltext = await details.get_fulltext_details('claims', document).then(
      () => null,
      (error) => error
    );

    system.datasources = original.datasources;
    system.datasource = original.datasource;
    navigatorApp.ui.notify = original.notify;
    return {
      providers,
      unsupported,
      no_country,
      details_values,
      no_fulltext,
      notify,
    };
  });

  expect(result.providers).toEqual({
    ops: 'EPO/OPS',
    espacenet: 'EPO/Espacenet',
    depatisconnect: 'DPMA/DEPATISnet',
    ificlaims: 'IFI CLAIMS',
  });
  expect(result.unsupported).toBeUndefined();
  expect(result.no_country).toBeUndefined();
  expect(result.details_values.description).toBe('description');
  expect(result.details_values.claims).toBe('claims');
  expect(result.details_values.unknown).toBeUndefined();
  expect(result.no_fulltext.html).toBe('No data available');
  expect(result.notify.length).toBeGreaterThanOrEqual(2);
});

test('renders legacy and multilingual fulltext panels', async ({ page }) => {
  await open_modules(page);
  const result = await page.evaluate(async () => {
    const details = navigatorApp.document_details;
    const container = $(
      '<div id="fulltext-container" data-identifier="EP1">' +
        '<div class="document-details-spinner"></div>' +
        '<div data-area="fulltext"></div>' +
      '</div>'
    ).appendTo('body');

    navigatorApp.nataraja = navigatorApp.nataraja || {};
    const selected = [];
    details.nataraja = {
      select_left: () => selected.push('left'),
      select_right: () => selected.push('right'),
    };

    const resolved = (data, label) => $.Deferred().resolve(data, label).promise();
    const rejected = (data) => $.Deferred().reject(data).promise();

    details.display_fulltext(resolved(
      { html: '<p>Legacy text</p>', lang: 'EN' },
      'EPO/OPS'
    ), {
      element: container,
      type: 'description',
      title: 'Description',
    });
    await new Promise((resolve) => setTimeout(resolve, 30));
    const legacy = container.find('[data-area="fulltext"]').html();

    details.display_fulltext(resolved(
      {
        EN: { text: '<p>English</p>', lang: 'EN' },
        DE: { text: '<p>German</p>', lang: 'DE' },
        FR: { text: '<p>French</p>', lang: 'FR' },
      },
      'EPO/OPS'
    ), {
      element: container,
      type: 'claims',
      title: 'Claims',
    });
    await new Promise((resolve) => setTimeout(resolve, 30));
    const multilingual = container.find('[data-area="fulltext"]').html();

    details.display_fulltext(rejected({ html: '<p>Failure text</p>' }), {
      element: container,
      type: 'description',
      title: 'Description',
    });
    await new Promise((resolve) => setTimeout(resolve, 30));
    const failure = container.find('[data-area="fulltext"]').html();

    container.find('[data-area="fulltext"]').append(
      '<div data-component="nataraja">' +
        '<a href="#" data-action="comparison-select-left">left</a>' +
        '<a href="#" data-action="comparison-select-right">right</a>' +
      '</div>'
    );
    details.setup_fulltext_tools(container);
    container.find('[data-action="comparison-select-left"]').trigger('click');
    container.find('[data-action="comparison-select-right"]').trigger('click');

    details.indicate_activity(container, true);
    const shown = container.find('.document-details-spinner').css('display');
    details.indicate_activity(container, false);
    const hidden = container.find('.document-details-spinner').css('display');

    const citation_button = details.get_citations_environment_button(
      {
        has_citations: () => false,
        get_patent_citation_list: () => [],
        get_same_citations_query: () => '',
        get_citing_query: () => '',
        get_publication_number: () => 'EP1',
      },
      { members: true }
    );

    container.remove();
    return { legacy, multilingual, failure, selected, shown, hidden, citation_button };
  });

  expect(result.legacy).toContain('Legacy text');
  expect(result.legacy).toContain('EPO/OPS');
  expect(result.multilingual).toContain('English');
  expect(result.multilingual).toContain('German');
  expect(result.multilingual).toContain('French');
  expect(result.failure).toContain('Failure text');
  expect(result.selected).toEqual(['left', 'right']);
  expect(result.shown).not.toBe('none');
  expect(result.hidden).toBe('none');
  expect(result.citation_button.length).toBeGreaterThan(0);
});

test('renders document views and handles template errors', async ({ page }) => {
  await open_modules(page);
  const result = await page.evaluate(() => {
    const require = window.__webpackRequire;
    const { OpsExchangeDocumentView } = require(
      '../../../patzilla-ui/navigator/app/document/document-view.js'
    );
    const { OpsExchangeDocument } = require(
      '../../../patzilla-ui/access/epo-ops.js'
    );

    const model = new OpsExchangeDocument({
      '@country': 'EP',
      '@doc-number': '1000000',
      '@kind': 'A1',
      'bibliographic-data': {
        'publication-reference': {
          'document-id': [
            {
              '@document-id-type': 'docdb',
              country: { $: 'EP' },
              'doc-number': { $: '1000000' },
              kind: { $: 'A1' },
              date: { $: '20200101' },
            },
          ],
        },
      },
      abstract: [{ '@lang': 'en', p: [{ $: 'Abstract' }] }],
    });
    const view = new OpsExchangeDocumentView({ model });
    view.render();
    view.onBeforeRender();
    view.onBeforeDestroy();
    view.onDomRefresh();
    const rendered = view.el.innerHTML.length;

    const broken_view = new OpsExchangeDocumentView({
      model: new Backbone.Model(),
    });
    let error;
    try {
      broken_view.render();
    } catch (exception) {
      error = exception.message;
    }
    error = error || broken_view.model.get('error_message');

    return { rendered, error };
  });

  expect(result.rendered).toBeGreaterThan(0);
  expect(result.error).toBeTruthy();
});

test('configures document, details, and carousel interface handlers', async ({ page }) => {
  await page.route(
    (url) => url.pathname.includes('/image/info'),
    (route) => route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({ META: { 'drawing-total-count': 3 } }),
    })
  );

  await open_modules(page);
  const result = await page.evaluate(async () => {
    const calls = [];
    const original = {
      visibility: navigatorApp.ui.do_element_visibility,
      basket_actions: navigatorApp.basket_bind_actions,
      user_module: navigatorApp.user_has_module,
      notify_locked: navigatorApp.ui.notify_module_locked,
    };
    navigatorApp.ui.do_element_visibility = () => calls.push('visibility');
    navigatorApp.basket_bind_actions = () => calls.push('basket-actions');
    navigatorApp.user_has_module = () => true;
    navigatorApp.ui.notify_module_locked = (module) => calls.push('locked:' + module);

    $('body').append(
      '<div class="cql-query">query</div>' +
      '<div class="abstract">abstract</div>' +
      '<button class="btn-popover"></button>' +
      '<span class="inid-tooltip" title="Title">INID</span>' +
      '<div class="ops-collection-entry" data-document-number="EP1">' +
        '<a class="document-anchor" style="position:fixed;top:0;left:0">anchor</a>' +
        '<div class="btn-popover"></div>' +
        '<button class="family-citations-shortcut-button"></button>' +
        '<ul class="document-details-chooser">' +
          '<li><button class="active" data-bs-toggle="tab" data-details-type="biblio">Biblio</button></li>' +
          '<li><button data-bs-toggle="tab" data-details-type="description">Description</button></li>' +
          '<li><button data-bs-toggle="tab" data-details-type="claims">Claims</button></li>' +
          '<li><button data-bs-toggle="tab" data-details-type="family">Family</button></li>' +
        '</ul>' +
        '<div class="drawings-carousel" data-totalcount="1">' +
          '<div class="carousel-inner">' +
            '<div class="carousel-item active"><img src="/missing.png"></div>' +
          '</div>' +
          '<button class="carousel-control-prev"></button>' +
          '<button class="carousel-control-next"></button>' +
          '<button class="carousel-control-rotate"></button>' +
          '<div class="drawing-number"></div><div class="drawing-totalcount"></div>' +
        '</div>' +
      '</div>'
    );

    const errors = {};
    const run = (name, action) => {
      try {
        action();
        return true;
      } catch (error) {
        errors[name] = String(error);
        return false;
      }
    };

    const base = navigatorApp.document_base;
    const details = navigatorApp.document_details;
    const carousel = navigatorApp.document_carousel;
    const setup = {
      base: run('base', () => base.setup_ui()),
      details: run('details', () => details.setup_ui()),
      carousel: run('carousel', () => carousel.setup_ui()),
    };

    const entry = $('.ops-collection-entry');
    const anchor = entry.find('.document-anchor');
    base.get_collection_entry_by_element(anchor[0]);
    base.get_document_by_element(anchor[0]);
    base.dim(anchor[0]);
    base.bright(anchor[0]);

    entry.find('.family-citations-shortcut-button').trigger('click');
    entry.find('.document-details-chooser button[data-details-type="description"]').trigger('show.bs.tab');
    entry.find('.document-details-chooser button[data-details-type="family"]').trigger('show.bs.tab');
    entry.find('.drawings-carousel').trigger('slid.bs.carousel');
    entry.find('.carousel-control-prev').trigger('click');
    entry.find('.carousel-control-next').trigger('click');
    entry.find('.carousel-control-rotate').trigger('click', 'counter');
    entry.find('.drawings-carousel img').trigger('error');

    await new Promise((resolve) => setTimeout(resolve, 50));

    navigatorApp.ui.do_element_visibility = original.visibility;
    navigatorApp.basket_bind_actions = original.basket_actions;
    navigatorApp.user_has_module = original.user_module;
    navigatorApp.ui.notify_module_locked = original.notify_locked;
    entry.remove();
    return { calls, setup, errors };
  });

  expect(result.setup.base).toBeTruthy();
  expect(result.setup.details).toBeTruthy();
  expect(result.setup.carousel).toBeTruthy();
  expect(result.calls).toContain('visibility');
  expect(result.calls).toContain('basket-actions');
  expect(result.errors).toEqual({});
});
