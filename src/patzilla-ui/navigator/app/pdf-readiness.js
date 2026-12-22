// -*- coding: utf-8 -*-
// (c) 2014-2026 Andreas Motl <andreas.motl@ip-tools.org>
'use strict';

const PRINT_MODE = 'print';
const STATE_ATTRIBUTE = 'pdfState';

/**
 * Set the PDF readiness marker, but only for print-mode pages.
 *
 * The PDF renderer waits for `data-pdf-state="ready"` before printing. This
 * prevents it from capturing the page before asynchronous search results have
 * been rendered.
 */
export function set_pdf_state(app, state) {
    if (app.options.config.get('mode') !== PRINT_MODE) {
        return;
    }
    document.documentElement.dataset[STATE_ATTRIBUTE] = state;
}

/**
 * Wire print-mode readiness signals into the navigator lifecycle.
 */
export function setup_pdf_readiness(app) {
    if (app.options.config.get('mode') !== PRINT_MODE) {
        return;
    }

    let pdf_state;

    function update_state(state) {
        pdf_state = state;
        set_pdf_state(app, state);
    }

    // A print URL with a query starts a search after application boot. Start in
    // loading state, so the renderer cannot observe the initial page as ready.
    update_state(app.options.config.get('query') ? 'loading' : 'ready');

    // Ignore stale events and readiness callbacks from superseded searches.
    let active_search = null;
    let search_generation = 0;

    app.on('search:before', function(search_info) {
        search_generation += 1;
        active_search = search_info;
        update_state('loading');
    });

    app.on('search:failure', function(search_info, xhr) {
        // Ignore failures from searches superseded by a newer search.
        if (search_info !== active_search) {
            return;
        }
        // A 404 is displayed as valid empty results, not as a failed export.
        if (!xhr || xhr.status !== 404) {
            update_state('error');
        }
    });

    app.on('results:ready', function(search_info) {
        // Only completion of the active search may mark the page printable.
        if (search_info !== active_search) {
            return;
        }
        // Defer until all synchronous results:ready handlers have populated the
        // DOM, then wait for fonts before declaring the page printable.
        const generation = search_generation;
        const fonts_ready = document.fonts ? document.fonts.ready : Promise.resolve();
        fonts_ready.then(function() {
            window.requestAnimationFrame(function() {
                if (generation === search_generation && pdf_state !== 'error') {
                    update_state('ready');
                }
            });
        });
    });
}
