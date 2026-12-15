// -*- coding: utf-8 -*-
// (c) 2014-2026 Andreas Motl <andreas.motl@ip-tools.org>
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

    // The plugin does not apply the initial dismiss option to its icon.
    if (options.dismiss !== undefined) {
        widget.raty('dismiss', Boolean(options.dismiss));
    }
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

    attributes: {
        'role': 'listitem',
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
        data.rated = Boolean(data.score);
        data.is_new = !data.seen && !data.dismiss && !data.rated;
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
        this.el.setAttribute('data-document-number', this.model.get('number'));

        // Rating actions feed back into the shared collection model.
        setup_rating_widget($(this.el).find('.basket-editor-item-rating'), {
            number: this.model.get('number'),
            score: this.model.get('score'),
            dismiss: this.model.get('dismiss'),
        });

        // Copy the sanitized document number from the current row.
        navigatorApp.ui.copy_to_clipboard_bind_button(
            'text/plain',
            this.model.get('number'),
            {
                element: $(this.el).find('.basket-editor-item-copy')[0],
                wrapper: this.el,
            }
        );
    },

    on_remove: function(event) {
        event.preventDefault();
        navigatorApp.remove_from_basket(this.model.get('number'));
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
        // Ignore dangling entries and rows hidden by the active filters.
        return Boolean(child.model.get('number')) && this.is_visible(child.model);
    },

    viewComparator: function(view) {
        // Show the most recently added document first. Collection order
        // breaks ties when timestamps only have second precision.
        var time = Date.parse(view.model.get('timestamp'));
        var index = this.collection.indexOf(view.model);
        return isNaN(time) ? -index : -time * 1000 - index;
    },

    collectionEvents: {
        // Re-sort and re-filter when fetched entries receive their state.
        'change': 'sort',
    },

    events: {
        'submit .basket-editor-add': 'on_add',
        'paste #basket-editor-input': 'on_paste',
        'change .basket-editor-filter': 'on_filter_change',
        'click #basket-filter-all': 'on_filter_all',
        'click #basket-editor-review-button': 'on_review',
        'click #basket-editor-clear-button': 'on_clear',
    },

    initialize: function(options) {
        options = options || {};
        this.model = options.model;
        this.filters = {
            seen: true,
            dismissed: true,
            rated: true,
            new: true,
        };
        this.listenTo(this.model, 'change:add change:remove change:rate', this.update_summary);
        this.listenTo(this.collection, 'add remove reset change', this.update_summary);
    },

    onRender: function() {
        this.update_summary();

        // Copy the currently visible numbers in list order.
        navigatorApp.ui.copy_to_clipboard_bind_button(
            'text/plain',
            () => this.get_visible_numbers().join('\n'),
            {
                element: $(this.el).find('#basket-editor-copy-button')[0],
                wrapper: this.el,
            }
        );
    },

    is_visible: function(model) {
        var seen = Boolean(model.get('seen'));
        var dismissed = Boolean(model.get('dismiss'));
        var rated = Boolean(model.get('score'));
        var unassigned = !seen && !dismissed && !rated;

        if (seen && !this.filters.seen) {
            return false;
        }
        if (dismissed && !this.filters.dismissed) {
            return false;
        }
        if (rated && !this.filters.rated) {
            return false;
        }
        if (unassigned && !this.filters.new) {
            return false;
        }
        return true;
    },

    get_entry_count: function() {
        return _.filter(this.collection.models, function(entry) {
            return Boolean(entry.get('number'));
        }).length;
    },

    get_visible_count: function() {
        return _.filter(this.collection.models, function(entry) {
            return Boolean(entry.get('number')) && this.is_visible(entry);
        }, this).length;
    },

    get_visible_numbers: function() {
        return $(this.el).find('.basket-editor-item').map(function() {
            // Read the attribute directly: jQuery .data() coerces "null" to null.
            return this.getAttribute('data-document-number');
        }).get();
    },

    update_summary: function() {
        if (!this.el) {
            return;
        }

        var total = this.get_entry_count();
        var visible = this.get_visible_count();
        var noun = total === 1 ? 'document' : 'documents';
        var label;

        if (visible === total) {
            label = total + ' ' + noun;
        } else {
            label = visible + ' of ' + total + ' ' + noun;
        }

        $(this.el).find('.basket-editor-entry-count').text(label);
        $(this.el).find('.basket-editor-list').prop('hidden', visible === 0);
        $(this.el).find('.basket-editor-empty').prop('hidden', visible > 0);
        $(this.el).find('#basket-editor-empty-text').text(
            total === 0 ?
                'Your collection is empty. Add document numbers above, or ' +
                'rate documents while browsing search results.' :
                'No documents match the active filters.'
        );
        $(this.el).find('#basket-editor-review-button, #basket-editor-clear-button')
            .prop('disabled', total === 0);
        $(this.el).find('#basket-editor-copy-button')
            .prop('disabled', visible === 0);
    },

    add_numbers: function(text) {
        var numbers = parse_document_numbers(text);
        if (!numbers.length) {
            return;
        }

        var _this = this;
        var input = $(this.el).find('#basket-editor-input');
        input.val('');
        $.when(this.model.add_multi(numbers)).then(function() {
            input.trigger('focus');
        }, function() {
            // Restore only numbers that are still missing after the batch.
            var missing = _.filter(numbers, function(number) {
                return !_this.model.exists(number);
            });
            if (!input.val().trim() && missing.length) {
                input.val(missing.join(', '));
            }
            navigatorApp.ui.notify(
                'Could not add all documents to the collection. Please try again.',
                {type: 'error', icon: 'glyphicon-plus'}
            );
            input.trigger('focus');
        });
    },

    on_add: function(event) {
        event.preventDefault();
        this.add_numbers($(this.el).find('#basket-editor-input').val());
    },

    on_paste: function(event) {
        var input = event.delegateTarget || event.target;

        // Let the browser complete partially typed numbers at the caret.
        if (input.value.trim()) {
            return;
        }

        // Add clipboard content directly, accepting multi-line lists.
        event.preventDefault();
        var text = (event.originalEvent || event).clipboardData.getData('text');
        this.add_numbers(text);
    },

    on_filter_change: function(event) {
        // Keep selected categories visible; checked means included.
        var target = event.delegateTarget || event.target;
        this.filters[$(target).data('filter')] = target.checked;
        this.filter();
        this.update_summary();
    },

    on_filter_all: function(event) {
        event.preventDefault();
        this.filters = {
            new: true,
            dismissed: true,
            rated: true,
            seen: true,
        };
        $(this.el).find('.basket-editor-filter').prop('checked', true);
        this.filter();
        this.update_summary();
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
            _this.model.clear().then(function() {
                // The list updates from collection events.
            }, function() {
                navigatorApp.ui.notify(
                    'Could not clear the collection. Please try again.',
                    {type: 'error', icon: 'glyphicon-trash'}
                );
            });
        }, function() {
            // Keep the collection when the confirmation is dismissed.
        });
    },

    scroll_to_entry: function(number) {
        var item = $(this.el).find('.basket-editor-item').filter(function() {
            return $(this).attr('data-document-number') === String(number);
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
