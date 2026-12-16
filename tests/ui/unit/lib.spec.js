// (c) 2014-2026 Andreas Motl <andreas.motl@ip-tools.org>
// Exercise shared utility helpers.
const { test, expect } = require('../coverage.fixture');
const { open_modules } = require('./support');

test.use({ storageState: { cookies: [], origins: [] } });

test('formats, sorts, sanitizes, and disposes utility data', async ({ page }) => {
  await open_modules(page);
  const result = await page.evaluate(() => {
    const collection = new Backbone.Collection([
      { name: 'Beta', value: 2 },
      { name: 'Alpha', value: 1 },
    ]);
    const sorted = sortCollectionByField(collection, 'name', 'descending');
    const ascending = sortCollectionByField(collection, 'name', 'ascending');

    const component_root = $(
      '<div><button class="btn-popover" title="Tip">Tip</button>' +
      '<span class="inid-tooltip" title="INID">INID</span></div>'
    ).appendTo('body');
    bootstrap.Popover.getOrCreateInstance(component_root.find('.btn-popover')[0]);
    bootstrap.Tooltip.getOrCreateInstance(component_root.find('.inid-tooltip')[0]);
    dispose_bootstrap_components(component_root);
    const popover = bootstrap.Popover.getInstance(component_root.find('.btn-popover')[0]);
    const tooltip_instance = bootstrap.Tooltip.getInstance(
      component_root.find('.inid-tooltip')[0]
    );

    const result = {
      today: today_iso(),
      html: htmlentities('Kevin & <Zonneveld> "quoted" \'single\''),
      html_no_double: htmlentities('&amp;<tag>', 'ENT_QUOTES', null, false),
      decoded: htmlDecodeRelaxed('&lt;p&gt;Text&lt;/p&gt;'),
      sorted: sorted.pluck('name'),
      ascending: ascending.pluck('name'),
      sanitized: sanitize_non_ascii('  äöü ABC  '),
      empty_sanitized: sanitize_non_ascii(''),
      height: getDocumentHeight(),
      dotted: dotted_reference({ a: { b: 42 } }, 'a.b'),
      isodate: isodate_compact_to_verbose('20200102'),
      empty_isodate: isodate_compact_to_verbose(null),
      filename: now_iso_filename(),
      human: now_iso_human(),
      iso: now_iso(),
      timestamp: timestamp(),
      popover_disposed: popover == null,
      tooltip_disposed: tooltip_instance == null,
    };

    component_root.remove();
    return result;
  });

  expect(result.today).toMatch(/^\d{4}-\d{2}-\d{2}$/);
  expect(result.html).toContain('&amp;');
  expect(result.html).toContain('&lt;Zonneveld&gt;');
  expect(result.html_no_double).toBe('&amp;&lt;tag&gt;');
  expect(result.decoded).toBe('<p>Text</p>');
  expect(result.sorted).toEqual(['Beta', 'Alpha']);
  expect(result.ascending).toEqual(['Alpha', 'Beta']);
  expect(result.sanitized).toBe('ABC');
  expect(result.empty_sanitized).toBe('');
  expect(result.height).toBeGreaterThan(0);
  expect(result.dotted).toBe(42);
  expect(result.isodate).toBe('2020-01-02');
  expect(result.empty_isodate).toBeUndefined();
  expect(result.filename).toMatch(/^\d{4}-\d{2}-\d{2}_\d{2}-\d{2}-\d{2}$/);
  expect(result.human).toMatch(/^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}$/);
  expect(result.iso).toContain('T');
  expect(result.timestamp).toContain('T');
  expect(result.popover_disposed).toBeTruthy();
  expect(result.tooltip_disposed).toBeTruthy();
});
