// -*- coding: utf-8 -*-
// (c) 2014-2019 Andreas Motl <andreas.motl@ip-tools.org>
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

    tagName: "tr",
    template: require('./keyword-editor-item.html'),

    initialize: function() {
        //console.log('KeywordEditorEntryView.initialize');
    },

    templateContext: {
    },

    onDomRefresh: function() {
        //console.log('KeywordEditorEntryView.onDomRefresh');
    },

    events: {
    },

});

const KeywordEditorView = CollectionView.extend({

    tagName: "div",
    id: "keyword-editor",
    className: "workspace-panel",
    template: require('./keyword-editor.html'),
    childView: KeywordEditorEntryView,
    childViewContainer: 'tbody',

    initialize: function() {
        console.log('KeywordEditorView.initialize');
        this.data_loaded = false;
        this.loading = true;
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

        // Apply the configured highlighting styles.
        this.collection.each(function(model) {
            var class_name = 'highlight-strong-' + model.get('name');
            var style = model.get('style');
            style = _(style).extend(navigatorApp.keywords.styles_strong);
            $('.' + class_name).css(style);
        });

        // Mark the editor ready after the fetch-driven rerender.
        this.loading = false;
        this.set_loading(false);
        this.el.dataset.ready = 'true';
        this.bind_actions();
    },

    on_keyword_added: function(model) {
        // Enable rows added after the initial load.
        if (this.loading) {
            return;
        }
        var view = this;
        window.setTimeout(function() {
            view.enable_row(model.get('name'));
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
        }, 0);
    },

    enable_row: function(name) {
        $(this.el).find('textarea[data-name="' + name + '"]').prop('disabled', false);
    },

    set_loading: function(loading) {
        // Prevent edits until the fetched rows are stable.
        $(this.el).find('textarea, #keyword-editor-save-button').prop('disabled', loading);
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
                $.when(view.save_models()).then(function() {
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
        // Read the expected state from the visible editor controls.
        var expected = {};
        $(this.el).find('textarea[data-name]').each(function() {
            var name = $(this).data('name');
            expected[name] = _.map($(this).val().split(','), function(item) {
                return item.trim();
            });
        });
        return expected;
    },

    save_models: function() {
        var deferred = $.Deferred();
        var _this = this;
        var expected = this.get_editor_keywords();

        if (_.isEmpty(expected)) {
            deferred.resolve();
            return deferred.promise();
        }

        this.collection.fetch({success: function(response) {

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

            // Verify persistence before reporting success.
            $.when.apply($, saves).then(function() {
                _this.collection.fetch({
                    success: function(response) {
                        var persisted = {};
                        _.each(response.models, function(model) {
                            persisted[model.get('name')] = model.get('keywords') || [];
                        });
                        var matches = _.every(expected, function(keywords, name) {
                            return _.isEqual(persisted[name], keywords);
                        });
                        matches ? deferred.resolve() : deferred.reject();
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
        this.keywordmaps.fetch({success: function(response) {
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
