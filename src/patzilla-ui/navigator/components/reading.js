// -*- coding: utf-8 -*-
// (c) 2014-2026 Andreas Motl <andreas.motl@ip-tools.org>
'use strict';

import {MarionetteController} from "patzilla.lib.marionette";
const ToProgress = require('toprogress');

const ReadingController = MarionetteController.extend({

    initialize: function(options) {
        console.log('ReadingController.initialize');

        // Vendor-specific color of reading indicator
        var vendor = navigatorApp.options.config.get('vendor');
        var color = '#2f96b4';
        if (vendor == 'serviva') {
            color = '#3ebfd9';
        }

        var progressbar_options = {
            id: 'top-progress-bar',
            color: color,
            height: '2px',
            duration: 0.2
        }

        this.progressbar = new ToProgress(progressbar_options);
        this.listenTo(navigatorApp, 'document:entered', this.enter_document);
    },

    setup_ui: function() {
        // initial progress bar update for each result page
        this.update_progress(0);
    },

    enter_document: function(event) {
        //log('enter_document:', event);
        this.update_progress(event.element_index);
    },

    update_progress: function(item_page_index) {

        var metadata = navigatorApp.metadata;
        //log('metadata:', metadata);

        var result_count = metadata.get('result_count');
        var page_number  = metadata.get('pagination_current_page');
        var page_size    = metadata.get('page_size');

        // v1: naive
        var element_index = item_page_index;

        // v2: more sophisticated - didn't work out!
        //var element_in_viewport = navigatorApp.viewport.get_document();
        //var element_index = element_in_viewport.parent('.row').index();

        //log('element_index:', element_index);

        //log('result_count:', result_count);

        var telemetry_valid =
            (result_count != null && result_count != undefined && result_count > 0) &&
            (page_number  != null && page_number  != undefined) &&
            (page_size    != null && page_size    != undefined && page_size > 0);

        // compute ratio of current reading progress
        if (telemetry_valid) {
            // `element_index` is 1-based and denotes the position of the current
            // result on the current page. Compute its position within the whole
            // result set, and clamp the ratio to the valid progress range.
            var element_number = ((page_number - 1) * page_size) + element_index;
            var ratio = Math.max(0, Math.min((element_number / result_count) * 100, 100));

            //log('element_number:', element_number);
            //log('ratio:', ratio);

            // update progress widget
            this.progressbar.setProgress(ratio);
        }
    },

});

// setup plugin
navigatorApp.on("before:start", function(options) {
    this.reading = new ReadingController();
    this.listenTo(this, 'results:ready', function() {
        this.reading.setup_ui();
    });
});
