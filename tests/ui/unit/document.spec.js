// (c) 2014-2026 Andreas Motl <andreas.motl@ip-tools.org>
// Exercise document fulltext, family, carousel, and comment handling.
const { test, expect } = require('../coverage.fixture');
const { open_modules } = require('./support');

test.use({ storageState: { cookies: [], origins: [] } });

const OPS_DOCUMENT_PAYLOAD = {
  'ops:world-patent-data': {
    'ops:biblio-search': {
      '@total-result-count': '1',
      'ops:query': { $: 'pn=EP0666667', '@syntax': 'CQL' },
      'ops:range': { '@begin': '1', '@end': '10' },
      'ops:search-result': {
        'exchange-documents': {
          'exchange-document': [
            {
              '@system': 'ops.epo.org',
              '@family-id': '10750037',
              '@country': 'EP',
              '@doc-number': '0666667',
              '@kind': 'A2',
              'bibliographic-data': {
                'publication-reference': {
                  'document-id': [
                    {
                      '@document-id-type': 'docdb',
                      country: { $: 'EP' },
                      'doc-number': { $: '0666667' },
                      kind: { $: 'A2' },
                      date: { $: '19950809' },
                    },
                    {
                      '@document-id-type': 'epodoc',
                      'doc-number': { $: 'EP0666667' },
                      date: { $: '19950809' },
                    },
                  ],
                },
                'application-reference': {
                  '@doc-id': '17109249',
                  'document-id': [
                    {
                      '@document-id-type': 'docdb',
                      country: { $: 'EP' },
                      'doc-number': { $: '95300331' },
                      kind: { $: 'A' },
                      date: { $: '19950119' },
                    },
                    {
                      '@document-id-type': 'epodoc',
                      'doc-number': { $: 'EP19950300331' },
                      date: { $: '19950119' },
                    },
                  ],
                },
                'invention-title': [
                  { $: 'Performance and status monitoring.', '@lang': 'en' },
                ],
              },
              abstract: { '@lang': 'en', p: { $: 'Abstract text.' } },
            },
          ],
        },
      },
    },
  },
};

function family_payload() {
  return {
    'ops:world-patent-data': {
      'ops:patent-family': {
        'ops:family-member': [
          {
            '@family-id': '1',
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
            'exchange-document': {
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
            },
          },
        ],
      },
    },
  };
}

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

test('renders compact, verbose, citation, and failed family views', async ({ page }) => {
  const payload = family_payload();
  await page.route(
    (url) => url.pathname.startsWith('/api/ops/publication/') &&
      url.pathname.endsWith('/family/inpadoc'),
    (route) => route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify(payload),
    })
  );

  await open_modules(page);
  const result = await page.evaluate(async () => {
    const details = navigatorApp.document_details;
    const require = window.__webpackRequire;
    const { OpsFamilyCollection } = require('../../../patzilla-ui/access/epo-ops.js');
    const original_fetch = OpsFamilyCollection.prototype.fetch;
    const document = {
      get: (name) => (name === 'datasource' ? 'ops' : undefined),
      get_publication_number: (format) => 'EP1000000A1',
    };
    const container = $(
      '<div><div class="document-details-content"></div></div>'
    ).appendTo('body');

    OpsFamilyCollection.prototype.fetch = function () {
      return {
        then: (callback) => {
          callback();
          return { fail: () => {} };
        },
        fail: () => {},
      };
    };

    details.display_family(document, container, 'compact');
    const compact = container.find('.document-details-content').html();
    details.display_family(document, container, 'verbose');
    const verbose = container.find('.document-details-content').html();
    details.display_family(document, container, 'citations');
    const citations = container.find('.document-details-content').html();
    details.display_family(document, container, 'unknown');
    const unknown = container.find('.document-details-content').html();

    OpsFamilyCollection.prototype.fetch = function () {
      return {
        then: () => ({ fail: (callback) => callback(new Error('family failed')) }),
      };
    };
    details.display_family(document, container, 'compact');
    const failure = container.find('.document-details-content').html();

    OpsFamilyCollection.prototype.fetch = original_fetch;
    container.remove();
    return { compact, verbose, citations, unknown, failure };
  });

  expect(result.compact.length).toBeGreaterThan(0);
  expect(result.verbose.length).toBeGreaterThan(0);
  expect(result.citations.length).toBeGreaterThan(0);
  expect(result.unknown).toBe('');
  expect(result.failure).toContain('No family information available');
});

test('updates carousel metadata and PDF headings', async ({ page }) => {
  await open_modules(page);
  const result = await page.evaluate(() => {
    const carousel = navigatorApp.document_carousel;
    const container = $(
      '<div class="ops-collection-entry">' +
        '<div class="drawing-number"></div>' +
        '<div class="drawing-totalcount"></div>' +
        '<div class="drawings-carousel">' +
          '<div class="carousel-inner">' +
            '<div class="carousel-item active"><img></div>' +
            '<div class="carousel-item"><img></div>' +
          '</div>' +
          '<button class="carousel-control-prev"></button>' +
          '<button class="carousel-control-next"></button>' +
        '</div>' +
      '</div>'
    ).appendTo('body');
    const widget = container.find('.drawings-carousel');

    const index = carousel.carousel_item_index(widget);
    widget.data('totalcount', 1);
    carousel.update_carousel_metadata(widget);
    const one = {
      number: container.find('.drawing-number').text(),
      total: container.find('.drawing-totalcount').text(),
      prev: container.find('.carousel-control-prev').css('display'),
    };
    widget.data('totalcount', 5);
    carousel.update_carousel_metadata(widget);
    const many = {
      total: container.find('.drawing-totalcount').text(),
      prev: container.find('.carousel-control-prev').css('display'),
    };
    widget.removeData('totalcount');
    carousel.update_carousel_metadata(widget);
    const unknown = container.find('.carousel-control-next').css('display');

    const first_load = carousel.carousel_load_drawing(widget, 1);
    const second_load = carousel.carousel_load_drawing(widget, 1);
    widget.data('totalcount', 1);
    const done_load = carousel.carousel_load_drawing(widget, 1);

    container.remove();
    return { index, one, many, unknown, first_load, second_load, done_load };
  });

  expect(result.index).toBe(1);
  expect(result.one.number).toBe('1');
  expect(result.one.total).toBe('/1');
  expect(result.one.prev).toBe('none');
  expect(result.many.total).toBe('/5');
  expect(result.many.prev).not.toBe('none');
  expect(result.unknown).toBe('none');
  expect(result.first_load).toBeDefined();
  expect(result.second_load).toBeDefined();
  expect(result.done_load).toBeDefined();
});

test('renders document views and placeholder states', async ({ page }) => {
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

test('renders documents, comments, and comment hotkeys', async ({ page }) => {
  await page.route(
    (url) => url.pathname === '/api/ops/published-data/search',
    (route) => route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify(OPS_DOCUMENT_PAYLOAD),
    })
  );

  await page.goto('/navigator/view/pn/EP0666667A2');
  await expect(page.locator('.ops-collection-entry')).toHaveCount(1);
  await expect(page.locator('.comment-button')).toHaveCount(1);

  await page.evaluate(() => {
    const manager = $('.comment-button').data('comment_manager');
    $('.comment-button').trigger('click');
    manager.toggle_edit();
    manager.comment_text.get_widget().show();
  });
  const textarea = page.locator('.area-comment-text textarea');
  await expect(textarea).toBeVisible();
  await textarea.fill('A comment for this document.');
  await textarea.blur();
  await expect
    .poll(async () => (
      await page.locator('.comment-button').evaluate((element) =>
        $(element).data('comment_manager').model.get('text')
      )
    ))
    .toBe('A comment for this document.');

  const comment = await page.evaluate(async () => {
    const manager = $('.comment-button').data('comment_manager');
    const saved = manager.model.get('text');
    manager.comment_text.clear();
    manager.toggle_edit();
    manager.comment_text.focus_textarea();
    navigatorApp.comments.toggle_by_element($('.ops-collection-entry'));
    navigatorApp.comments.toggle_all();
    $(document).trigger($.Event('keydown', { which: 67, keyCode: 67, shiftKey: true }));
    return {
      saved,
      comments: navigatorApp.comments.store.length,
    };
  });

  expect(comment.saved).toBe('A comment for this document.');
  expect(comment.comments).toBeGreaterThanOrEqual(1);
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
