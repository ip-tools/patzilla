// -*- coding: utf-8 -*-
// (c) 2014-2026 Andreas Motl <andreas.motl@ip-tools.org>
import {MarionetteController} from "patzilla.lib.marionette";
require('./loader.js');

const EmbeddingController = MarionetteController.extend({

    initialize: function() {

        log('Embed options:', this.options);

        this.url = URL.parse(window.location.href);
        log('Embed URL:', this.url);

        // Use parameters from url first
        this.type = this.url.searchParams.get('type');
        this.mode = this.url.searchParams.get('mode');
        this.pubnumber = this.url.searchParams.get('pn');

        // Parameters from options (ex. embed_options) take precedence
        if (this.options && this.options.matchdict) {
            var field = this.options.matchdict.field;
            var value = this.options.matchdict.value;
            if (field && value) {
                if (field == 'pn') {
                    this.type = 'patent';
                    this.pubnumber = value;
                }
            }
        }

        this.hide_umbrella();
    },

    hide_umbrella: function() {
        $('.header-container').hide();
        $('.workspace-header').hide();
        $('#ops-pagination-region-top').hide();
        $('#ops-pagination-region-bottom').hide();
        //$('.page-footer').hide();
        //$('.page-footer').prev().hide();
        $('.footer-help').hide();
        $('#project-chooser-area').hide();
        $('#querybuilder-basket-area').hide();
    },

    hide_regions: function() {
        navigatorApp.mainView.getRegion('queryBuilderRegion').empty();
        navigatorApp.mainView.getRegion('basketRegion').empty();
        navigatorApp.mainView.getRegion('metadataRegion').empty();
    },

    run: function() {
        this.hide_regions();
        this.hide_umbrella();
        if (this.pubnumber) {
            navigatorApp.perform_listsearch({}, undefined, [this.pubnumber], 1, 'pn', 'OR');
        } else {
            navigatorApp.ui.user_alert('404 Not Found', 'warning');
        }
    },

    process_results: function() {
        navigatorApp.mainView.getRegion('basketRegion').empty();

        /*
        log('results:', navigatorApp.metadata.get('result_count_received'));
        if (!navigatorApp.metadata.get('result_count_received')) {
            navigatorApp.ui.user_alert('No results for given criteria.', 'warning');
            return;
        }
        */

        if (this.type == 'patent') {
            $('#ops-collection-region').show();

        } else if (this.type == 'drawings') {

            if (this.mode == 'carousel') {

                // find drawings carousel
                var carousel = $('.drawings-carousel').parent();

                // make up carousel element as a pseudo ops-collection-entry, transfer document-number
                var document_number = carousel.closest('.ops-collection-entry').data('document-number');
                carousel.addClass('ops-collection-entry');
                carousel.attr('data-document-number', document_number);

                // massage carousel child elements
                //carousel.removeClass('col-5');
                carousel.find('.drawing-info').removeClass('col-12');

                $('body').html(carousel);

                navigatorApp.document_carousel.setup_ui();

            } else {
                navigatorApp.ui.user_alert('Unknown mode "' + this.mode + '" for type "drawings".', 'error');
                $('#ops-collection-region').hide();
            }

        } else {
            //navigatorApp.ui.user_alert('Unknown embed type.', 'error');
            $('#ops-collection-region').hide();
        }

    },

});

$(function() {

    console.info("Start application [embedded]");
    navigatorApp.options.config.set('embedded', true);

    navigatorApp.on('before:start', function(options) {

        this.embeddingController = new EmbeddingController(embed_options);

        this.listenTo(this, 'application:ready', function() {
            this.embeddingController.run();
        });

        this.listenTo(this, 'results:ready', function() {
            this.embeddingController.process_results();
        });

    });

    // Transfer some options to application before booting
    if (embed_options && embed_options.params) {
        if (embed_options.params.context) {
            navigatorApp.options.config.set('context', embed_options.params.context);
        }
        if (embed_options.params.mode) {
            navigatorApp.options.config.set('mode', embed_options.params.mode);
        }
    }

    navigatorApp.start();
    navigatorApp.trigger('application:init');

    // Automatically run search after bootstrapping application.
    // However, from now on [2014-05-21] this gets triggered by "project:ready" events.
    // We keep this here in case we want to switch gears / provide a non-persistency
    // version of the tool for which the chance is likely, i.e. for a website embedding
    // component.
    //navigatorApp.perform_search();

});
