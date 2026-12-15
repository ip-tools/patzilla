// -*- coding: utf-8 -*-
// (c) 2014-2026 Andreas Motl <andreas.motl@ip-tools.org>
'use strict';

import {View, Region, CollectionView} from 'marionette';
import {MarionetteController} from "patzilla.lib.marionette";

require('jquery.highlight.bartaz');

const KeywordMapModel = Backbone.RelationalModel.extend({

    sync: Backbone.localforage.sync('KeywordMap'),
    //collection: ProjectCollection,

    defaults: {
        name: null,
        keywords: [],
        style: null,
    },

    // initialize model
    initialize: function() {
        console.log('KeywordMapModel.initialize');
        // backbone-relational backward-compat
        if (!this.fetchRelated) this.fetchRelated = this.getAsync;
    },

});

const KeywordMapCollection = Backbone.Collection.extend({
    sync: Backbone.localforage.sync('KeywordMap'),
    model: KeywordMapModel,

    // initialize model
    initialize: function() {
        console.log('KeywordMapCollection.initialize');
    },

});


const KeywordEditorEntryView = View.extend({

    tagName: 'div',
    className: 'keyword-editor-row',
    template: require('./keyword-editor-item.html'),

    // Keep the style name on the row for tests and styling hooks.
    attributes: function() {
        return {'data-name': this.model.get('name')};
    },

    ui: {
        field: '.keyword-editor-field',
        chips: '.keyword-editor-chips',
        input: '.keyword-editor-input',
        count: '.keyword-editor-count',
        copy: '.keyword-editor-copy',
    },

    events: {
        'click @ui.field': 'on_field_click',
        'keydown @ui.input': 'on_input_keydown',
        'paste @ui.input': 'on_input_paste',
        'blur @ui.input': 'on_input_blur',
        'click .keyword-editor-chip-remove': 'on_chip_remove',
    },

    initialize: function() {
        // Keep edits local until the "Save keywords" action persists them.
        this.keywords = this.get_model_keywords();
    },

    get_model_keywords: function() {
        var keywords = this.model.get('keywords') || [];
        return _.compact(_.map(keywords, function(keyword) {
            return String(keyword).trim();
        }));
    },

    onRender: function() {
        this.render_chips();
    },

    onBeforeDestroy: function() {
        // Release the ClipboardJS instance bound to this row.
        var element = this.el && this.el.querySelector('.keyword-editor-copy');
        if (element && element.clipboard) {
            element.clipboard.destroy();
            element.clipboard = null;
        }
    },

    bind_copy_action: function() {
        if (!navigatorApp.ui || !this.ui.copy.length) {
            return;
        }
        // Copy the row as a newline-separated keyword list.
        navigatorApp.ui.copy_to_clipboard('text/plain', function() {
            return this.get_keywords().join('\n');
        }.bind(this), {element: $(this.ui.copy)});
    },

    render_chips: function() {
        var chips = $(this.ui.chips);
        chips.empty();

        _.each(this.keywords, function(keyword, index) {
            var chip = $('<span class="keyword-editor-chip" role="listitem"/>');
            $('<span class="keyword-editor-chip-text"/>')
                .text(keyword)
                .appendTo(chip);
            $('<button type="button" class="keyword-editor-chip-remove"/>')
                .attr('data-index', index)
                .attr('aria-label', 'Remove keyword ' + keyword)
                .attr('title', 'Remove keyword')
                .append('<span class="material-icons" aria-hidden="true">close</span>')
                .appendTo(chip);
            chips.append(chip);
        });

        this.update_summary();

        // Refresh the copy binding after chip changes so it always reflects
        // the current row contents.
        this.bind_copy_action();
    },

    update_summary: function() {
        var count = this.keywords.length;
        var label = 'No keywords';
        if (count === 1) {
            label = '1 keyword';
        } else if (count > 1) {
            label = count + ' keywords';
        }
        $(this.ui.count).text(label);
        this.el.classList.toggle('has-keywords', count > 0);
    },

    get_keywords: function() {
        return this.keywords.slice(0);
    },

    parse_keywords: function(text) {
        // Commas and newlines separate lists. Spaces stay inside keywords.
        return _.compact(_.map(String(text).split(/[\r\n,]+/), function(keyword) {
            return keyword.trim();
        }));
    },

    add_keywords: function(values) {
        var added = false;
        var _this = this;

        _.each(values, function(value) {
            value = String(value).trim();
            if (!value) {
                return;
            }

            // Highlighting is case-insensitive, so deduplicate likewise.
            var duplicate = _.some(_this.keywords, function(keyword) {
                return keyword.toLowerCase() === value.toLowerCase();
            });
            if (duplicate) {
                return;
            }

            _this.keywords.push(value);
            added = true;
        });

        if (!added) {
            return false;
        }

        this.render_chips();
        this.trigger('keywords:changed');
        return true;
    },

    commit_input: function() {
        var input = $(this.ui.input);
        var value = input.val();
        input.val('');
        if (!value || !value.trim()) {
            return false;
        }
        return this.add_keywords(this.parse_keywords(value));
    },

    remove_keyword: function(index) {
        if (index < 0 || index >= this.keywords.length) {
            return;
        }
        this.keywords.splice(index, 1);
        this.render_chips();
        this.trigger('keywords:changed');
    },

    on_input_keydown: function(event) {
        var original = event.originalEvent || event;

        // Never commit a half-composed IME candidate.
        if (original.isComposing || event.keyCode === 229) {
            return;
        }

        var key = event.key;
        if (key === 'Enter' || key === ',') {
            event.preventDefault();
            this.commit_input();
            return;
        }

        // Backspace on an empty input removes the trailing chip.
        if (key === 'Backspace' && !$(this.ui.input).val() && this.keywords.length) {
            event.preventDefault();
            this.remove_keyword(this.keywords.length - 1);
        }
    },

    on_input_paste: function(event) {
        // Marionette delegates native events, so read clipboardData directly.
        var clipboard = event.clipboardData || (event.originalEvent && event.originalEvent.clipboardData);
        if (!clipboard) {
            return;
        }

        var text = clipboard.getData('text');
        if (!text || !/[\r\n,]/.test(text)) {
            return;
        }

        // Turn pasted keyword lists into chips, retaining single-value pastes.
        event.preventDefault();
        this.add_keywords(this.parse_keywords(text));
    },

    on_input_blur: function() {
        // Blurring commits a draft so it is not silently lost on save.
        this.commit_input();
    },

    on_field_click: function(event) {
        if ($(event.target).closest('.keyword-editor-chip-remove').length) {
            return;
        }
        $(this.ui.input).trigger('focus');
    },

    on_chip_remove: function(event) {
        event.preventDefault();
        // Marionette marks the matched delegate target on native events.
        var button = event.delegateTarget || event.target;
        var index = parseInt($(button).attr('data-index'), 10);
        this.remove_keyword(index);
        $(this.ui.input).trigger('focus');
    },

});

const KeywordEditorView = CollectionView.extend({

    tagName: "div",
    id: "keyword-editor",
    className: "workspace-panel",
    template: require('./keyword-editor.html'),
    childView: KeywordEditorEntryView,
    childViewContainer: '.keyword-editor-rows',

    childViewEvents: {
        'keywords:changed': 'on_keywords_changed',
    },

    initialize: function() {
        console.log('KeywordEditorView.initialize');
        this.data_loaded = false;
        this.loading = true;
        this.dirty = false;
        this.edit_version = 0;
        this.listenTo(this.collection, 'add', this.on_keyword_added);
        this.listenTo(this.collection, 'reset', this.on_keywords_reset);
    },

    setup_ui: function() {
        var view = this;

        // Load data before rendering the editor rows.
        if (!this.data_loaded) {
            this.data_loaded = true;
            this.loading = true;
            this.set_loading(true);
            this.collection.fetch({success: function() {
                view.render();
                view.setup_ui();
            }});
            return;
        }

        // Apply the configured highlighting styles to the row badges.
        this.collection.each(this.apply_style, this);

        // Mark the editor ready after the fetch-driven rerender.
        this.loading = false;
        this.set_loading(false);
        this.set_dirty(false);
        this.el.dataset.ready = 'true';
        this.bind_actions();
    },

    apply_style: function(model) {
        // Style the badge for one keyword map, using its configured colors.
        var class_name = 'highlight-strong-' + model.get('name');
        var style = model.get('style');
        style = _(style).extend(navigatorApp.keywords.styles_strong);
        $('.' + class_name).css(style);
    },

    on_keyword_added: function(model) {
        // Enable and style rows added after the initial load.
        if (this.loading) {
            return;
        }
        var view = this;
        window.setTimeout(function() {
            view.enable_row(model.get('name'));
            view.apply_style(model);
        }, 0);
    },

    on_keywords_reset: function() {
        // Child rows render after the reset event.
        if (this.loading) {
            return;
        }
        var view = this;
        window.setTimeout(function() {
            view.set_loading(false);
            view.collection.each(view.apply_style, view);
        }, 0);
    },

    on_keywords_changed: function() {
        // Track edits for the footer status and save button.
        if (this.loading) {
            return;
        }
        this.edit_version += 1;
        this.set_dirty(true);
    },

    set_dirty: function(dirty) {
        this.dirty = Boolean(dirty);

        var $status = $(this.el).find('#keyword-editor-status');
        $status
            .text(this.dirty ? 'Unsaved changes' : '')
            .toggleClass('is-dirty', this.dirty);

        // Emphasize saving while edits are pending.
        $(this.el).find('#keyword-editor-save-button')
            .toggleClass('btn-primary', this.dirty)
            .toggleClass('btn-outline-primary', !this.dirty);
    },

    enable_row: function(name) {
        $(this.el).find('input[data-name="' + name + '"]').prop('disabled', false);
    },

    set_loading: function(loading) {
        // Prevent edits until the fetched rows are stable.
        $(this.el).find('input, #keyword-editor-save-button').prop('disabled', loading);
    },

    onAttach: function() {
        this.setup_ui();
    },

    onBeforeDestroy: function() {
        $('#keyword-editor-save-button').off('.keywordEditor');
    },

    bind_actions: function() {
        var view = this;

        $('#keyword-editor-save-button')
            .off('click.keywordEditor')
            .on('click.keywordEditor', function() {
                $.when(view.save_models()).then(function(save_version) {
                    // Keep edits made while the save was pending marked as
                    // unsaved, because they are not part of that snapshot.
                    view.set_dirty(view.edit_version !== save_version);
                    navigatorApp.keywords.unhighlight();
                    navigatorApp.keywords.highlight();
                    navigatorApp.ui.notify(
                        'Keywords saved.',
                        {type: 'success', icon: 'glyphicon-edit'});
                }, function() {
                    navigatorApp.ui.notify(
                        'Could not save keywords.',
                        {type: 'error', icon: 'glyphicon-edit'});
                });
            });
    },

    get_editor_keywords: function() {
        // Read the expected state from the visible editor rows.
        var expected = {};
        this.children.each(function(child) {
            // A draft in the entry field belongs to the row's keyword list.
            child.commit_input();
            expected[child.model.get('name')] = child.get_keywords();
        });
        return expected;
    },

    save_models: function() {
        var deferred = $.Deferred();
        var _this = this;
        var expected = this.get_editor_keywords();

        // Capture the edit version of this snapshot. Committing drafts above
        // may have advanced it, so take it after reading the rows.
        var save_version = this.edit_version;

        if (_.isEmpty(expected)) {
            deferred.resolve(save_version);
            return deferred.promise();
        }

        // Fetch silently, because rebuilding the rows would discard edits
        // currently being made and duplicate child views.
        this.collection.fetch({silent: true, success: function(response) {

            var saves = [];
            var missing = false;

            _.each(expected, function(keywords, name) {

                // Find the matching keyword map by its stable name.
                var map = _.find(_this.collection.models, function(model) {
                    return model.get('name') === name;
                });
                if (!map) {
                    missing = true;
                    return false;
                }

                var save = $.Deferred();
                saves.push(save.promise());
                map.set('keywords', keywords);
                map.save(null, {
                    success: function() {
                        save.resolve();
                    },
                    error: function() {
                        save.reject();
                    },
                });

            });

            if (missing) {
                deferred.reject();
                return;
            }

            // Verify persistence without rebuilding the visible rows.
            $.when.apply($, saves).then(function() {
                _this.collection.fetch({
                    silent: true,
                    success: function(response) {
                        var persisted = {};
                        _.each(response.models, function(model) {
                            persisted[model.get('name')] = model.get('keywords') || [];
                        });
                        var matches = _.every(expected, function(keywords, name) {
                            return _.isEqual(persisted[name], keywords);
                        });
                        matches ? deferred.resolve(save_version) : deferred.reject();
                    },
                    error: function() {
                        deferred.reject();
                    },
                });
            }, function() {
                deferred.reject();
            });

        }, error: function() {
            deferred.reject();
        }});

        return deferred.promise();
    },

    events: {
    },

});


const KeywordsController = MarionetteController.extend({

    initialize: function(options) {
        console.log('KeywordsController.initialize');
        this.keywordmaps = new KeywordMapCollection();
        this.setup_fixtures();
        this.module_name = 'keywords-user';
        this.module_available = navigatorApp.user_has_module(this.module_name);
    },

    // http://hslpicker.com/
    colors_light: {
        yellow:     {backgroundColor: 'hsla( 60, 100%, 88%, 1)'},
        green:      {backgroundColor: 'hsla(118, 100%, 88%, 1)'},
        orange:     {backgroundColor: 'hsla( 16, 100%, 88%, 1)'},
        turquoise:  {backgroundColor: 'hsla(174, 100%, 88%, 1)'},
        blue:       {backgroundColor: 'hsla(195, 100%, 88%, 1)'},
        violet:     {backgroundColor: 'hsla(247, 100%, 88%, 1)'},
        magenta:    {backgroundColor: 'hsla(315, 100%, 88%, 1)'},
    },

    colors_strong: {
        yellow:     {backgroundColor: 'hsla( 60, 100%, 80%, 1)'},
        green:      {backgroundColor: 'hsla(118, 100%, 80%, 1)'},
        orange:     {backgroundColor: 'hsla( 16, 100%, 80%, 1)'},
        turquoise:  {backgroundColor: 'hsla(174, 100%, 80%, 1)'},
        blue:       {backgroundColor: 'hsla(195, 100%, 80%, 1)'},
        violet:     {backgroundColor: 'hsla(247, 100%, 80%, 1)'},
        magenta:    {backgroundColor: 'hsla(315, 100%, 80%, 1)'},
    },

    styles_strong: {
        /*
        textDecoration: 'underline',
        textDecorationLine: 'underline',
        textDecorationStyle: 'dotted',
        textDecorationColor: '#222222',
        */
        borderBottom: '1px dashed #333333',
        //borderLeft: '1px dotted #333333',
    },

    setup_fixtures: function() {
        var _this = this;
        this.keywordmaps.fetch({success: function(response) {
            if (response.length < _(_this.colors_strong).keys().length) {
                _.each(_(_this.colors_strong).keys(), function(style_name) {
                    var style = _this.colors_strong[style_name];
                    var keywordmap = new KeywordMapModel({
                        name: style_name,
                        style: style,
                    });
                    keywordmap.save();
                    _this.keywordmaps.add(keywordmap);
                });
            }
        }});

    },

    open_editor: function() {

        // The keyword editor is available to subscribers only.
        if (!this.module_available) {
            navigatorApp.ui.notify_module_locked(this.module_name);
            return false;
        }

        // Create and mount the editor once.
        if (!this.keyword_editor) {
            this.keyword_editor = new KeywordEditorView({collection: this.keywordmaps});
            this.keyword_region = new Region({el: '#keyword-editor-region'});
            this.keyword_region.show(this.keyword_editor);
        }
        return true;
    },

    highlight: function(element) {
        this.highlight_from_query(element);
        this.highlight_from_user(element);
    },

    unhighlight: function(element) {
        var highlight_selector = element;
        if (!highlight_selector) { highlight_selector = '.keyword'; }
        $(highlight_selector).unhighlight({className: 'highlight-base'});
    },

    highlight_from_query: function(element) {

        var highlight_selector = element;
        if (!highlight_selector) { highlight_selector = '.keyword'; }

        var style_queue = _(this.colors_light).keys();
        var style_queue_work;
        var _this = this;
        var keywords = navigatorApp.metadata.get('keywords');
        log('metadata.keywords:', keywords);
        _.each(keywords, function(keyword) {
            if (keyword) {

                // refill style queue
                if (_.isEmpty(style_queue_work)) {
                    style_queue_work = style_queue.slice(0);
                }

                // get next style available
                var style_name = style_queue_work.shift();
                var style = _this.colors_light[style_name];

                var class_name = 'keyword-light-' + style_name;

                // perform highlighting
                $(highlight_selector).highlight(keyword, {className: 'highlight-base ' + class_name, wholeWords: false, minLength: 3});

                // apply style
                $('.' + class_name).css(style);
            }
        });
    },

    highlight_from_user: function(element) {

        var highlight_selector = element;
        if (!highlight_selector) { highlight_selector = '.keyword'; }

        var _this = this;
        // Read the keywords without rebuilding an open keyword editor.
        this.keywordmaps.fetch({silent: true, success: function(response) {
            _.each(response.models, function(model) {
                var class_name = 'keyword-strong-' + model.get('name');
                var style = model.get('style');
                var keywords = model.get('keywords');
                _.each(keywords, function(keyword) {
                    if (!keyword) { return; }
                    $(highlight_selector).highlight(keyword, {className: 'highlight-base ' + class_name, wholeWords: false, minLength: 0});
                });
                style = _(style).extend(_this.styles_strong);
                $('.' + class_name).css(style);
            });
        }});

    },

});


// setup plugin
navigatorApp.on("before:start", function(options) {
    this.keywords = new KeywordsController();
    this.listenTo(this, 'results:ready', function() {
        this.keywords.highlight();
    });
    this.register_component('keywords');
});
