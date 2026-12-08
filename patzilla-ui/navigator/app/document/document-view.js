// -*- coding: utf-8 -*-
// (c) 2013-2018 Andreas Motl <andreas.motl@ip-tools.org>
'use strict';

import {View} from "marionette";

const {LinkMaker} = require("patzilla.navigator.util.linkmaker");
const {TemplateHelperMixin} = require("./util.js");
const {dispose_bootstrap_components} = require("patzilla.lib.util");

require('jquery.highlight.bartaz');

// TODO: Rename to DocumentView
export const OpsExchangeDocumentView = View.extend({

    template: require('./document-view.html'),
    tagName: 'div',
    className: 'row',

    regions: {
        region_comment_button: '#region-comment-button',
        region_comment_text: '#region-comment-text',
        region_stack_checkbox: '#region-stack-checkbox',
    },

    /*
    events: {
        'click .rank_up img': 'rankUp',
        'click .rank_down img': 'rankDown',
        'click a.disqualify': 'disqualify',
    },
    */

    initialize: function() {
        //log('OpsExchangeDocumentView::initialize');
    },

    onBeforeRender: function() {
        dispose_bootstrap_components(this.el);
    },

    onBeforeDestroy: function() {
        dispose_bootstrap_components(this.el);
    },

    // Namespace template variables to "data", also accounting for "templateContext".
    serializeData: function() {
        var data = _.clone(this.model.attributes);
        _.extend(data, this.templateContext());
        return {data: data};
    },

    render: function() {

        try {
            var args = Array.prototype.slice.apply(arguments);
            var result = View.prototype.render.apply(this, args);
            return result;

        } catch (error) {
            console.error('Error while rendering OpsExchangeDocumentView:', error.message, error.stack);
            var args = Array.prototype.slice.apply(arguments);
            this.model.set('error_message', error.message);
            this.template = require('./document-error.html');
            var result = View.prototype.render.apply(this, args);
            return result;
        }

    },

    onDomRefresh: function() {

        //log('OpsExchangeDocumentView::onDomRefresh');

        // Attach current model reference to result entry dom container so it can be used by different subsystems
        // A reference to the model is required for switching between document details (biblio/fulltext)
        // and for acquiring abstracts from third party data sources.
        // In other words, this is a central gateway between the jQuery DOM world and the Backbone Marionette world.
        // However, there should be better mechanisms. Investigate! (TODO)
        var container = this.find_container_element();
        $(container).prop('view', this);
        $(container).prop('ops-document', this.model);

        // Swap bibliographic details with placeholder information if we encounter appropriate signal
        // TODO: Really do this onDomRefresh?
        if (this.model.get('__type__') == 'ops-placeholder') {

            // Massage LinkMaker to be suitable for use from placeholder template
            this.model.linkmaker = new LinkMaker(this.model);

            // Add placeholder
            var html = require('./document-placeholder.html')({model: this.model});
            $(container).find('.ops-bibliographic-details').before(html);

            // Hide content area
            $(container).find('.ops-bibliographic-details').hide();

            // Hide other elements displaying bibliographic data
            $(container).find('.header-biblio,.document-details-chooser').css('visibility', 'hidden');

        }

        // Apply different display flavor at runtime: More verbose labels for INID codes
        var verbose_labels = navigatorApp.options.theme.get('feature.inid-verbose.enabled');
        if (verbose_labels) {
            this.enable_verbose_labels();
        }

        // Bootstrap 3+ no longer supports nested menus, so provide a polyfill.
        // https://stackoverflow.com/questions/47419550/multi-level-dropdown-in-bootstrap-3-3-4
        // https://codepen.io/SpielerJ/pen/WEvENo

        // Source - https://stackoverflow.com/a/45755948
        // Posted by Gerhard Götz, modified by community. See post 'Timeline' for change history
        // Retrieved 2026-11-04, License - CC BY-SA 4.0
        $('.dropdown-menu a.dropdown-toggle').off('click').on('click', function(e) {
        if (!$(this).next().hasClass('show')) {
            $(this).parents('.dropdown-menu').first().find('.show').removeClass('show');
        }
        var $subMenu = $(this).next('.dropdown-menu');
        $subMenu.toggleClass('show');

        $(this).parents('span.btn-group').on('hidden.bs.dropdown', function(e) {
            $('.dropdown-submenu .show').removeClass('show');
        });
        return false;
        });

    },

    find_container_element: function() {
        var container = $(this.el).find('.ops-collection-entry');
        return container;
    },

    enable_verbose_labels: function() {
        var container = this.find_container_element();
        var definitions = container.find('.document-details dl dt[class=inid-tooltip]');
        //log('DocumentView definitions:', definitions);
        definitions.each(function(index, element) {

            //log('DocumentView element:', element);
            var element = $(element);

            // Destroy tooltip
            element.removeClass('inid-tooltip');
            var tooltip = bootstrap.Tooltip.getInstance(element[0]);
            tooltip && tooltip.dispose();

            // Make it look like a <h5> element
            element.css({'width': '100%', 'margin': '10px'});

            // Compute and set more verbose content
            var inid = element.html();
            var title = element.attr('title');
            var content = title + ' ' + inid;
            element.html(content);

            // Reduce margin of next DOM node
            var dd = $(element[0].nextElementSibling);
            dd.removeClass('dl-horizontal-inline-container');
            dd.css('margin-left', '20px');
        });
    },

    signalDrawingLoaded: function() {
        if (this.model.get('__type__') == 'ops-placeholder') {

            // Skip swapping in the first drawing if document has alternative representations on the same result page
            var has_alternatives = !_.isEmpty(this.model.get('alternatives_local'));
            if (has_alternatives) {
                return;
            }

            // Show content area again
            var container = this.find_container_element();
            $(container).find('.ops-bibliographic-details').show();

            // We don't have any bibliographic data to display, so swap to informational message
            var details = $(container).find('.ops-bibliographic-details').find('.document-details');
            var info = $('<div class="col-lg-7"></div>');
            details.replaceWith(info);

            //log('model:', this.model);
            var document_number = this.model.get_document_number();
            var message_not_available =
                'Bummer, OPS does not deliver any bibliographic data for the document "' + document_number + '" ' +
                    'and offers no alternative documents to consider.' +
                    '<br/><br/>' +
                    'However, a drawing was found in one of the upstream patent databases. ' +
                    'Please consider checking with the appropriate domestic office by selecting the ' +
                    '<a class="btn"><i class="glyphicon glyphicon-globe glyphicon-large"></i></a> icon in the header bar of this document.' +
                    '<br/><br/>' +
                    'If the document is not available in any form which satisfies your needs, ' +
                    'do not hesitate to report this problem to us!';

            navigatorApp.ui.user_alert(message_not_available, 'info', info);
        }
    },

});

_.extend(OpsExchangeDocumentView.prototype, TemplateHelperMixin);
