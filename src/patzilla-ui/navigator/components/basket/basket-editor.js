// -*- coding: utf-8 -*-
// (c) 2013-2026 Andreas Motl, Elmyra UG
'use strict';

import {CollectionView, View} from 'marionette';
import moment from 'moment';
import urlJoin from 'url-join';
const {sanitize_non_ascii} = require("patzilla.lib.util");

require('raty');

// Initialize a rating widget for a document entry.
export function setup_rating_widget(element, options) {
    options = options || {};
    var widget = $(element);
    var number = options.number || widget.data('document-number');
    widget.raty({
        number: 3,
        score: options.score,
        dismiss: Boolean(options.dismiss),
        hints: ['slightly relevant', 'relevant', 'important'],
        cancel: true,
        cancelHint: 'not relevant',
        dismissible: true,
        action: function(data) {
            if (options.action) {
                options.action(number, data.score, data.dismiss);
            } else {
                navigatorApp.document_rate(number, data.score, data.dismiss);
            }
        },
    });
}

// Parse a user-provided list of document numbers.
export function parse_document_numbers(text) {
    if (!text) {
        return [];
    }
    return _(text.split(/[,;\r\n]+/))
        .chain()
        .map(function(item) {
            return sanitize_non_ascii(item);
        })
        .filter(function(item) {
            return Boolean(item);
        })
        .value();
}

// Render a single collection entry with rating and removal actions.
const BasketEditorEntryView = View.extend({

    tagName: 'div',
    className: 'basket-editor-item',
    template: require('./basket-editor-item.html'),

    modelEvents: {
        'change': 'render',
    },

    attributes: function() {
        return {
            'data-document-number': this.model.get('number'),
            'role': 'listitem',
        };
    },

    events: {
        'click .basket-editor-item-remove': 'on_remove',
    },

    serializeData: function() {
        var data = this.model.toJSON();
        var number = sanitize_non_ascii(data.number || '');
        var baseurl = navigatorApp.permalink.get_baseurl_patentview();

        data.number = number;
        data.url = urlJoin(baseurl, '/view/pn/', number);
        data.seen = Boolean(data.seen);
        data.dismiss = Boolean(data.dismiss);
        data.added = '';
        data.added_title = '';

        if (data.timestamp) {
            var timestamp = moment(data.timestamp);
            data.added = timestamp.fromNow();
            data.added_title = timestamp.format('YYYY-MM-DD HH:mm');
        }

        return data;
    },

    onRender: function() {
        // Rating actions feed back into the shared collection model.
        setup_rating_widget($(this.el).find('.basket-editor-item-rating'), {
            number: this.model.get('number'),
            score: this.model.get('score'),
            dismiss: this.model.get('dismiss'),
        });
    },

    on_remove: function(event) {
        event.preventDefault();
        navigatorApp.basketModel.remove(this.model.get('number'));
    },

});

/**
 * Edit the project collection as a list of documents with inline actions.
 */
export const BasketEditorView = CollectionView.extend({

    id: 'basket-editor',
    className: 'basket-editor',
    template: require('./basket-editor.html'),
    childView: BasketEditorEntryView,
    childViewContainer: '.basket-editor-list',

    viewFilter: function(child) {
        // Ignore dangling entries left behind by older storage versions.
        return Boolean(child.model.get('number'));
    },

    collectionEvents: {
        // Re-evaluate filtered rows when a fetched entry gets its number.
        'change:number': 'filter',
    },

    events: {
        'submit .basket-editor-add': 'on_add',
        'paste #basket-editor-input': 'on_paste',
        'click #basket-editor-review-button': 'on_review',
        'click #basket-editor-clear-button': 'on_clear',
    },

    initialize: function(options) {
        options = options || {};
        this.model = options.model;
        this.listenTo(this.model, 'change:add change:remove change:rate', this.update_summary);
        this.listenTo(this.collection, 'add remove reset change', this.update_summary);
    },

    onRender: function() {
        this.update_summary();
    },

    get_entry_count: function() {
        return _.filter(this.collection.models, function(entry) {
            return Boolean(entry.get('number'));
        }).length;
    },

    update_summary: function() {
        if (!this.el) {
            return;
        }

        var count = this.get_entry_count();
        var label = count === 1 ? '1 document' : count + ' documents';

        $(this.el).find('.basket-editor-entry-count').text(label);
        $(this.el).find('.basket-editor-list').prop('hidden', count === 0);
        $(this.el).find('.basket-editor-empty').prop('hidden', count > 0);
        $(this.el).find('#basket-editor-review-button, #basket-editor-clear-button')
            .prop('disabled', count === 0);
    },

    add_numbers: function(text) {
        var numbers = parse_document_numbers(text);
        if (!numbers.length) {
            return;
        }

        var _this = this;
        var input = $(this.el).find('#basket-editor-input');
        input.val('');
        $.when(this.model.add_multi(numbers)).always(function() {
            input.trigger('focus');
        });
    },

    on_add: function(event) {
        event.preventDefault();
        this.add_numbers($(this.el).find('#basket-editor-input').val());
    },

    on_paste: function(event) {
        // Add clipboard content directly, accepting multi-line lists.
        event.preventDefault();
        var text = (event.originalEvent || event).clipboardData.getData('text');
        this.add_numbers(text);
    },

    on_review: function(event) {
        event.preventDefault();
        navigatorApp.projectWorkspace.activate('review');
    },

    on_clear: function(event) {
        event.preventDefault();
        var _this = this;
        navigatorApp.ui.confirm(
            'Remove all documents from the collection?'
        ).then(function() {
            _this.model.clear();
        }, function() {
            // Keep the collection when the confirmation is dismissed.
        });
    },

    scroll_to_entry: function(number) {
        var item = $(this.el).find('.basket-editor-item').filter(function() {
            return $(this).data('document-number') === number;
        });
        if (!item.length) {
            return;
        }

        item[0].scrollIntoView({block: 'nearest'});
        item.addClass('basket-editor-item-highlight');
        window.setTimeout(function() {
            item.removeClass('basket-editor-item-highlight');
        }, 1200);
    },

});
