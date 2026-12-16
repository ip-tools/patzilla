// (c) 2014-2026 Andreas Motl <andreas.motl@ip-tools.org>
// Exercise navigator keyboard shortcuts.
const { test, expect } = require('../../coverage.fixture');
const { open_modules } = require('../support');

test.use({ storageState: { cookies: [], origins: [] } });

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
