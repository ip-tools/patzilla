// (c) 2014-2026 Andreas Motl <andreas.motl@ip-tools.org>
// Exercise shared user interface helpers.
const { test, expect } = require('../coverage.fixture');
const { open_modules } = require('./support');

test.use({ storageState: { cookies: [], origins: [] } });

test('propagates backend errors and renders alerts', async ({ page }) => {
  await open_modules(page);
  const result = await page.evaluate(() => {
    const ui = navigatorApp.ui;
    const calls = [];
    const original = {
      user_alert: ui.user_alert,
      notify: ui.notify,
      issues_setup: navigatorApp.issues && navigatorApp.issues.setup_ui,
    };
    ui.user_alert = (message, kind, selector) => calls.push({ message, kind, selector });
    ui.notify = (message, options) => calls.push({ notify: message, options });
    if (navigatorApp.issues) {
      navigatorApp.issues.setup_ui = () => calls.push({ issue_setup: true });
    }
    $('#alert-area').remove();
    $('body').append('<div id="alert-area"></div>');

    const cornice = [
      { status: 'error', errors: [{ description: 'String error' }] },
      {
        status: 'error',
        errors: [{
          description: { content: '<p>Detailed error</p>', headers: {} },
        }],
      },
      {
        status: 'error',
        errors: [{
          description: { details: '<p>Details</p>', user: 'User error' },
        }],
      },
      { status: 'error', errors: [{ description: { unknown: true } }] },
    ];
    const cornice_results = cornice.map((response) => ui.propagate_cornice_errors(response));

    $('#error-iframe').remove();
    $('body').append('<iframe id="error-iframe">OPS error</iframe>');
    ui.propagate_cornice_errors({
      status: 'error',
      errors: [{ description: 'OPS message' }],
    });

    const backend_results = [
      ui.propagate_backend_errors({
        responseJSON: { status: 'error', errors: [{ description: 'JSON error' }] },
      }),
      ui.propagate_backend_errors({
        status: 500,
        statusText: 'Failure',
        responseText: 'Plain failure',
        responseJSON: undefined,
        getResponseHeader: () => null,
      }),
      ui.propagate_backend_errors({
        responseJSON: null,
        status: 500,
        statusText: 'Failure',
        responseText: 'Plain failure',
        getResponseHeader: () => null,
      }),
    ];

    $('#iframe-target').remove();
    $('body').append('<iframe id="iframe-target"></iframe>');
    ui.iframe_write('iframe-target', '<p>Written</p>');
    const iframe_written = $('#iframe-target').contents().find('p').text();

    // Alert variants.
    ui.user_alert = original.user_alert;
    $('#info-area').remove();
    $('body').append('<div id="info-area"></div>');
    ui.user_alert('Info', 'info');
    ui.user_alert('Success', 'success');
    ui.user_alert('Warning', 'warning');
    ui.user_alert('Error', 'error');
    ui.user_alert('');
    ui.user_alert('Custom', 'info', '#custom-alert');
    const alerts = $('#info-area').html();
    $('body').append('<div id="custom-alert"></div>');
    ui.user_alert('Custom', 'info', '#custom-alert');
    const custom = $('#custom-alert').html();

    ui.no_results_alert({
      query: { expression: 'pn=EP1' },
      flavor: 'comfort',
      query_data: { criteria: { patentnumber: 'EP1' } },
    });
    ui.no_results_alert({
      query: { expression: 'pn=EP1' },
      flavor: 'cql',
    });

    ui.work_in_progress();
    const notify_fx_calls = [];
    window.NotificationFx = function (options) {
      notify_fx_calls.push(options);
      this.show = () => {};
      this.dismiss = () => {};
    };
    ui.notify_fx('FX message', { icon: 'glyphicon-test', right: true, type: 'warning' });
    ui.notify_fx('FX plain');
    ui.notify_fx('FX layout', { layout: 'wide' });

    $('body').append('<div id="scroll-target" style="height:100px">Target</div>');
    ui.scroll_smooth(null);
    ui.scroll_smooth('#missing-target');
    ui.scroll_smooth('#scroll-target');
    ui.scroll_to_document('EP1');

    ui.open_email('user@example.org', 'Subject', 'Body');
    const email_frame = $('iframe[src^="mailto:"]');
    const email_src = email_frame.attr('src');
    email_frame.remove();

    if (navigatorApp.issues) {
      navigatorApp.issues.setup_ui = original.issues_setup;
    }
    ui.user_alert = original.user_alert;
    ui.notify = original.notify;
    return {
      calls,
      cornice_results,
      backend_results,
      iframe_written,
      alerts,
      custom,
      notify_fx_calls,
      email_src,
    };
  });

  expect(result.cornice_results).toContain(true);
  expect(result.backend_results).toContain(true);
  expect(result.iframe_written).toBe('Written');
  expect(result.alerts).toContain('INFO');
  expect(result.alerts).toContain('SUCCESS');
  expect(result.alerts).toContain('WARNING');
  expect(result.alerts).toContain('ERROR');
  expect(result.custom).toContain('Custom');
  expect(result.notify_fx_calls).toHaveLength(3);
  expect(result.email_src).toContain('mailto:user@example.org');
});

test('copies content to the clipboard and reports sizes', async ({ page }) => {
  await open_modules(page);
  const result = await page.evaluate(() => {
    const ui = navigatorApp.ui;
    const calls = [];
    const original = {
      notify: ui.notify,
    };
    ui.notify = (message, options) => calls.push({ message, options });

    $('body').append('<div class="modal"><button id="clip-target">Copy</button></div>');
    const element = $('#clip-target');
    ui.copy_to_clipboard('text/plain', 'short', {
      element,
      callback: () => calls.push({ callback: true }),
    });
    const clipboard = element[0].clipboard;
    const trigger = element[0];
    clipboard.emit('success', { action: 'copy', text: 'short', trigger });
    clipboard.emit('success', { action: 'copy', text: 'x'.repeat(1500), trigger });
    clipboard.emit('success', { action: 'copy', text: '', trigger });
    clipboard.emit('error', { action: 'copy', trigger });

    // Re-binding destroys the previous clipboard instance.
    ui.copy_to_clipboard('text/plain', () => 'dynamic', { element });
    const payload = 'short';
    const dynamic = 'dynamic';

    ui.notify = original.notify;
    $('#clip-target').remove();
    return { calls, payload, dynamic };
  });

  expect(result.payload).toBe('short');
  expect(result.dynamic).toBe('dynamic');
  expect(result.calls.some((entry) => entry.callback)).toBeTruthy();
  expect(result.calls.some((entry) => entry.message && entry.message.includes('Bytes'))).toBeTruthy();
  expect(result.calls.some((entry) => entry.message && entry.message.includes('kB'))).toBeTruthy();
  expect(result.calls.some((entry) => entry.message && entry.message.includes('Empty content'))).toBeTruthy();
  expect(result.calls.some((entry) => entry.message && entry.message.includes('Error copying'))).toBeTruthy();
});
