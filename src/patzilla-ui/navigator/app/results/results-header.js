// -*- coding: utf-8 -*-
// (c) 2013-2018 Andreas Motl <andreas.motl@ip-tools.org>
'use strict';

import {View} from 'marionette';
const {dispose_bootstrap_components} = require("patzilla.lib.util");

require('./style.css');

export const MetadataView = View.extend({
    tagName: "div",
    template: require('./results-header.html'),

    regions: {
        region_stack_opener: '#region-stack-opener',
    },

    templateContext: {},

    onBeforeRender: function() {
        dispose_bootstrap_components(this.el);
    },

    initialize: function() {
        log('MetadataView::initialize');
        this.templateContext.config = navigatorApp.options.config;
        this.listenTo(this.model, "change", this.render);
        this.listenTo(this, "render", this.setup_ui);
    },

    // Namespace template variables to "data", also accounting for "templateContext".
    serializeData: function() {
        var data = _.clone(this.model.attributes);
        _.extend(data, this.templateContext);
        return {data: data};
    },

    setup_ui: function() {
        log('MetadataView::setup_ui');

        // Display results either from OPS or from upstream
        $('.content-chooser > button[data-bs-toggle="tab"]').on('show.bs.tab', function (e) {
            // e.target // activated tab
            // e.relatedTarget // previous tab

            var list_type = $(this).data('list-type');
            var view;
            if (list_type === 'ops') {
                view = navigatorApp.collectionView;

            } else if (list_type === 'upstream') {
                view = navigatorApp.resultView;
            } else {
                console.error("Unknown list type:", list_type);
                return;
            }

            var listRegion = navigatorApp.mainView.getRegion('listRegion');
            if (listRegion.currentView !== view) {
                listRegion.detachView();
                listRegion.show(view);
            }

        });

        // Setup metadata information
        navigatorApp.trigger('metadataview:setup_ui');

        // Action: Expand all comment areas
        if (navigatorApp.component_enabled('comments')) {
            $('.action-expand-comments').off('click');
            $('.action-expand-comments').on('click', function(event) {
                navigatorApp.comments.toggle_all();
            });
        }

        // Action: Use stack mode
        if (navigatorApp.component_enabled('stack')) {
            $('.action-select-documents').off('click');
            $('.action-select-documents').on('click', function(event) {
                navigatorApp.stack.activate_all_stack();
            });

            $('.action-rate-documents').off('click');
            $('.action-rate-documents').on('click', function(event) {
                navigatorApp.stack.activate_all_rating();
            });

            // Update more user interface
            // FIXME: This just has to be done as MetadataView gets rerendered way too often!
            navigatorApp.stack.update_opener_view();

        }

    },

});
