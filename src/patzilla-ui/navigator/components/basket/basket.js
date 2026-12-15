// -*- coding: utf-8 -*-
// (c) 2014-2026 Andreas Motl <andreas.motl@ip-tools.org>
'use strict';

import {Region, View} from 'marionette';
import {MarionetteController} from "patzilla.lib.marionette";
import urlJoin from 'url-join';
import {ConfirmationDialog} from "patzilla.lib.mdc.dialog";
import {BasketEditorView, setup_rating_widget} from './basket-editor';
const memoize = require('memoize');
const localforage = require('localforage');
const {GenericResultView} = require("patzilla.navigator.components.results-dialog/views");
const {sanitize_non_ascii} = require("patzilla.lib.util");

require('patzilla.navigator.components.storage');
require('raty');


function BasketError(message) {
    this.name    = 'BasketError';
    this.message = message;
}

// Project collection of rated and seen basket entries.
export const BasketModel = Backbone.RelationalModel.extend({

    sync: Backbone.localforage.sync('Basket'),

    relations: [
        {
            type: Backbone.HasMany,
            key: 'entries',
            relatedModel: 'BasketEntryModel',
            collectionType: 'BasketEntryCollection',
            includeInJSON: Backbone.Model.prototype.idAttribute,

            // reverseRelation *must not* be defined for HasMany relationships, otherwise this will yield
            // empty collections unconditionally, especially after creating new parent objects
            /*
            reverseRelation: {
                type: Backbone.One,
                key: 'basket',
                // 'relatedModel' is automatically set to 'ProjectModel'
                includeInJSON: Backbone.Model.prototype.idAttribute,
            },
            */

        }
    ],

    defaults: {
    },

    initialize: function() {
        console.log('BasketModel.initialize', this);

        // backbone-relational backward-compat
        if (!this.fetchRelated) this.fetchRelated = this.getAsync;

        // memoize results of "get_numbers"
        this.wrap_cache('get_numbers');

    },

    // memoize results of method, invalidating cache on model change
    wrap_cache: function(funcname, context) {
        context = context || this;

        // cache return value of function
        this[funcname] = memoize(this[funcname], this);

        // method for invalidating the cache
        this.invalidate_cache = function() {
            //this[funcname].__cache.remove();
            this[funcname].__cache.purge();
        };

        // invalidate cache on all model change events
        //this.on('change', this.invalidate_cache);
        this.on('change:add', this.invalidate_cache);
        this.on('change:remove', this.invalidate_cache);
        this.on('change:rate', this.invalidate_cache);
    },

    // initialize model from url query parameters ("numberlist")
    init_from_query: function() {

        var _this = this;

        var numberlist = navigatorApp.options.config.get('numberlist');
        var context = navigatorApp.options.config.get('context');

        // Debugging
        //log('numberlist:', numberlist);
        //log('context:', context);

        var deferred = $.Deferred();

        if (numberlist) {

            numberlist = decodeURIComponent(numberlist);
            var entries = numberlist.split(/[,\n]/);

            if (context == 'viewer') {

                _this.save({'entries': []}, {
                    success: function() {
                        var deferreds = [];
                        $.when(_this.fetch_entries()).then(function() {
                            _(entries).each(function(entry) {
                                //log('entry:', entry);
                                var deferred = _this.add(entry);
                                deferreds.push(deferred);
                            });
                            deferreds.push(_this.fetch_entries());
                        });
                        // Wait for all "add" operations to finish before signalling success
                        $.when(deferreds_bundle(deferreds)).then(function() {
                            deferred.resolve();
                        })
                    },
                    error: function() {
                        console.error('Error creating basket from query parameters');
                        deferred.resolve();
                    },
                });

            } else {
                deferred.resolve();
            }

        } else {
            deferred.resolve();
        }

        return deferred.promise();
    },

    get_entry_by_number: function(item) {

        // Fix exception flood occurred on 2017-03-29
        var entries = this.get('entries');
        if (!entries) {
            return;
        }

        var entrymodels = entries.where({number: item});
        if (_.isEmpty(entrymodels)) {
            return;
        } else {
            return entrymodels[0];
        }
    },

    exists: function(number) {
        var item = this.get_entry_by_number(number);
        return item ? true : false;
    },

    // Serialize basket collection writes so overlapping operations cannot
    // persist stale entry references.
    persist_basket: function(basketData) {
        var _this = this;
        if (!this._basket_write_queue) {
            this._basket_write_queue = Promise.resolve();
        }

        this.sync._localeForageKeyFn(this);
        var basketKey = this.sync.localforageKey;
        basketData = basketData || this.toJSON();

        var write = this._basket_write_queue.then(function() {
            return localforage.setItem(basketKey, basketData);
        });

        // Keep later writes running after a failed one.
        this._basket_write_queue = write.catch(function() {});
        return write;
    },

    // Serialize collection mutations so lookups, snapshots, and commits
    // cannot overlap.
    enqueue_mutation: function(operation) {
        var _this = this;
        if (!this._mutation_queue) {
            this._mutation_queue = Promise.resolve();
        }

        var result = this._mutation_queue.then(function() {
            return operation();
        });

        // Keep later mutations running after a failed one.
        this._mutation_queue = result.catch(function() {});
        return result;
    },

    // Capture the current basket references, optionally excluding entry ids.
    basket_snapshot: function(excluded_ids) {
        this.sync._localeForageKeyFn(this);
        var basketData = this.toJSON();
        if (excluded_ids && excluded_ids.length) {
            basketData.entries = _.reject(basketData.entries || [], function(id) {
                return _.contains(excluded_ids, id);
            });
        }
        return basketData;
    },

    // Resolve the localforage key of an entry, assigning its id if needed.
    entry_storage_key: function(entry) {
        entry.sync._localeForageKeyFn(entry);
        return entry.sync.localforageKey;
    },

    // Write an entry record directly so storage failures are observable.
    persist_entry: function(entry) {
        return localforage.setItem(this.entry_storage_key(entry), entry.toJSON());
    },

    // Delete an entry record directly for the same reason.
    delete_entry_record: function(entry) {
        return localforage.removeItem(this.entry_storage_key(entry));
    },

    // Detach an entry from the live collection and fire relational cleanup.
    remove_live_entry: function(entry) {
        var entries = this.get('entries');
        entries.remove(entry);
        entry.trigger('destroy', entry, entries, {});
    },

    // Notify listeners without letting one bad handler reject a committed
    // storage operation.
    trigger_safely: function(event) {
        var args = Array.prototype.slice.call(arguments, 1);
        try {
            this.trigger.apply(this, [event].concat(args));
        } catch (error) {
            console.error('Error in basket event listener:', event, error);
        }
    },

    // add item to basket
    add: function(number, options) {
        var _this = this;
        return this.enqueue_mutation(function() {
            return _this.add_entry(number, options || {});
        });
    },

    // Add a single entry. Callers must hold the mutation queue.
    add_entry: function(number, options) {

        var _this = this;

        if (_.isEmpty(number)) return Promise.resolve();
        number = number.trim();
        if (_.isEmpty(number)) return Promise.resolve();

        var entry = this.get_entry_by_number(number);
        if (entry) {
            if (!options.reset_seen) {
                !options.bulk && _this.trigger_safely('change', _this);
                return Promise.resolve(entry);
            }

            // A checked write replaces the adapter's unchecked entry save.
            var previous = entry.get('seen');
            entry.set('seen', false);
            return this.persist_entry(entry).then(function() {
                _this.invalidate_cache();
                !options.bulk && _this.trigger_safely('change', _this);
                return entry;
            }, function(error) {
                entry.set('seen', previous);
                _this.invalidate_cache();
                throw error;
            });
        }

        // build basket entry
        entry = new BasketEntryModel({
            number: number,
            timestamp: now_iso(),

            // 2015-12-22: stop storing "title" attributes
            //title: title,

            /*basket: this,*/
            /*query: null,*/
        });

        if (options.reset_seen) {
            entry.set('seen', false);
        }

        // Write the entry record before adding its basket reference. On a
        // failed basket write, remove the uncommitted record so a retry
        // starts from a clean state.
        var entryKey = this.entry_storage_key(entry);
        return localforage.setItem(entryKey, entry.toJSON()).then(function() {
            var basketData = _this.basket_snapshot();
            basketData.entries = (basketData.entries || []).concat(entry.id);

            return _this.persist_basket(basketData).catch(function(error) {
                return localforage.removeItem(entryKey).catch(function(cleanupError) {
                    console.warn('Could not remove uncommitted basket entry:',
                        number, cleanupError);
                }).then(function() {
                    throw error;
                });
            });
        }).then(function() {
            // Publish to the live collection only after the checked commit.
            _this.invalidate_cache();
            _this.get('entries').add(entry);

            // Bulk mode keeps the single batch refresh, but result controls
            // still need the per-entry commit notification.
            if (options.bulk) {
                _this.trigger_safely('change:add', entry, number);
            } else {
                _this.trigger_safely('change', _this);
                _this.trigger_safely('change:add', entry, number);
            }

            return entry;
        }, function(error) {
            console.error('Error while saving basket entry:', error);
            throw error;
        });
    },

    add_multi: function(numberlist, options) {

        options = _.extend({}, options, {bulk: true});

        var _this = this;

        // Run the whole batch as one mutation and refresh once afterwards.
        return this.enqueue_mutation(function() {
            var results = [];
            var sequence = Promise.resolve();

            _.each(numberlist, function(number) {
                sequence = sequence.then(function() {
                    return _this.add_entry(number, options).then(function(value) {
                        results.push({status: 'fulfilled', value: value});
                    }, function(error) {
                        results.push({status: 'rejected', error: error});
                    });
                });
            });

            return sequence.then(function() {
                // Bulk updates bypass the single-entry cache invalidation.
                _this.invalidate_cache();
                return _this.refresh();
            }).then(function() {
                var failure = _.find(results, function(result) {
                    return result.status === 'rejected';
                });
                if (failure) {
                    throw failure.error;
                }
            });
        });
    },

    refresh: function() {
        var _this = this;
        return this.fetch_entries().then(function() {
            _this.trigger('change');
        });
    },

    // remove item from basket
    remove: function(number) {
        var _this = this;

        return this.enqueue_mutation(function() {
            var entry = _this.get_entry_by_number(number);
            if (!entry) {
                return Promise.resolve();
            }

            // Commit the basket without the entry before touching the live
            // collection or its record.
            return _this.persist_basket(_this.basket_snapshot([entry.id])).then(function() {
                _this.invalidate_cache();
                _this.remove_live_entry(entry);
                _this.trigger_safely('change:remove', entry, number);
                _this.trigger_safely('change', _this);

                // Orphaned records are harmless, so cleanup cannot undo removal.
                return _this.delete_entry_record(entry).catch(function(error) {
                    console.warn('Could not remove basket entry from storage:',
                        number, error);
                });
            });
        });
    },

    // remove all documents from the collection
    clear: function() {
        var _this = this;

        return this.enqueue_mutation(function() {
            var entries = _this.get('entries');
            var removed = _.map(_.filter(entries.models, function(entry) {
                return Boolean(entry.get('number'));
            }), function(entry) {
                return {
                    entry: entry,
                    number: entry.get('number'),
                };
            });

            if (!removed.length) {
                return Promise.resolve();
            }

            var removedIds = _.map(removed, function(item) {
                return item.entry.id;
            });

            // Commit the cleared basket before removing live entries, so a
            // failed write leaves the collection intact for a retry.
            return _this.persist_basket(_this.basket_snapshot(removedIds)).then(function() {
                // The adapter ignores removal errors, so delete records directly.
                var removals = _.map(removed, function(item) {
                    return _this.delete_entry_record(item.entry).catch(function(error) {
                        console.warn('Could not remove basket entry from storage:',
                            item.number, error);
                    });
                });

                return Promise.all(removals).then(function() {
                    // Detach every row before listeners run, so a listener
                    // error cannot leave a live entry whose record is gone.
                    _.each(removed, function(item) {
                        _this.remove_live_entry(item.entry);
                    });
                    _.each(removed, function(item) {
                        _this.trigger_safely('change:remove', item.entry, item.number);
                    });
                    _this.invalidate_cache();
                    _this.trigger_safely('change', _this);
                });
            });
        });
    },

    get_entries: function(options) {
        options = options || {};

        var entries = this.get('entries').models;
        //log('entries:', entries);

        entries = _(entries).reject(function(entry) {

            // let all entries pass
            //return false;

            if (entry.get('number') == undefined) {
                return true;
            }

            var score = entry.get('score');
            var seen = entry.get('seen');
            var dismiss = entry.get('dismiss');

            var outcome = false;
            if (options.dismiss != undefined) {
                if (options.dismiss == false && (dismiss == undefined || dismiss == false)) {
                    outcome = false;
                } else if (options.dismiss == true && dismiss == true) {
                    return false;
                } else {
                    return true;
                }
            }
            if (options.seen != undefined) {

                var outcome;
                if (options.seen == false && (seen == undefined || seen == false)) {
                    outcome |= false;
                } else if (seen == undefined) {
                    outcome |= options.seen;
                } else {
                    outcome |= seen == !options.seen;
                }

                // Debugging
                /*
                if (entry.get('number') == 'DE7914954U1') {
                    log('options:', options);
                    log('entry:', entry);
                    log('outcome:', outcome);
                }
                */

                return outcome;
            }
            return false;
        });

        return entries;

    },

    get_numbers: function(options) {
        options = options || {};

        if (options.honor_dismiss) {
            options.dismiss = false;
        }
        _(options).defaults({seen: false});
        //log('options:', options);

        var entries = this.get_entries(options);

        var numbers = entries.map(function(entry) {
            return sanitize_non_ascii(entry.get('number'));
        });
        //log('numbers:', numbers);

        return numbers;
    },

    empty: function(options) {
        var entries = this.get_entries(options);
        return entries.length == 0;
    },

    csv_list: function() {
        var entries = this.get_entries({'seen': false});
        return entries.map(function(entry) {
            var parts = [
                entry.get('number'),
                entry.get('score'),
                entry.get('dismiss')
            ];
            var line = parts.join(',');
            return line;
        });
    },

    get_records: function(options) {
        var entries = this.get_entries(options);
        var baseurl = navigatorApp.permalink.get_baseurl_patentview();
        return entries.map(function(entry) {
            var newentry = entry.toJSON();
            if (!newentry) { return; }
            newentry['number'] = sanitize_non_ascii(newentry['number']);
            newentry['url'] = urlJoin(baseurl, '/view/pn/', newentry['number']);
            return newentry;
        });
    },

    unicode_stars_list_email: function() {
        var nbsp = String.fromCharCode(160);
        var entries = this.get_entries({'seen': false});
        return entries.map(function(entry) {
            var dismiss_and_score = (entry.get('dismiss') ? '∅' : '') + _.string.repeat('★', entry.get('score'));
            var padlen = 10 - dismiss_and_score.length * 1.7;
            var padding = _.string.repeat(nbsp, padlen);
            var line = dismiss_and_score + padding + entry.get('number');
            return line;
        });
    },

    review: function(options) {

        var publication_numbers = this.get_numbers();
        //var publication_numbers = this.get_numbers({seen: true});
        //var publication_numbers = this.get_numbers({honor_dismiss: true});
        //log('publication_numbers:', publication_numbers);

        var hits = publication_numbers.length;

        // TODO: decouple from referencing the main application object e.g. by using events!?
        navigatorApp.set_datasource('review');
        navigatorApp.metadata.set('reviewmode', true);
        navigatorApp.metadata.dirty(true);
        navigatorApp.populate_metadata();
        navigatorApp.perform_listsearch(options, undefined, publication_numbers, hits, 'pn', 'OR');
    },

    // fetch all basket entries from datastore, one by one; this is nasty
    fetch_entries: function() {

        var _this = this;
        var main_deferred = $.Deferred();
        $.when(this.fetchRelated('entries')).then(function() {

            // TODO: refactor this to some common base class or mixin
            var deferreds = [];
            _this.get('entries').each(function(entry) {

                // prepare a deferred which will get resolved after successfully fetching an item from datastore
                var deferred = $.Deferred();
                deferreds.push(deferred.promise());

                entry.fetch({
                    success: function() {
                        deferred.resolve(entry);
                    },
                    error: function(e) {
                        // HACK: sometimes, the item has vanished while fetching from store, so let's recreate it
                        console.warn('Error while fetching basket entry:', e, entry);
                        _this.persist_entry(entry).then(function() {
                            console.log('Success when re-saving basket entry');
                            deferred.resolve(entry);
                        }, function(error) {
                            console.warn('Error when re-saving basket entry', error);
                            deferred.reject(error);
                        });
                    }
                });
            });

            $.when.apply($, deferreds).then(function() {
                main_deferred.resolve();
            }, function(error) {
                main_deferred.reject(error);
            });
        }, function(error) {
            // Propagate relation fetch failures so refresh callers can settle.
            main_deferred.reject(error);
        });

        return main_deferred.promise();

    },

    get_view_state: function(more) {

        more = more || {};

        var projectname = navigatorApp.project.get('name');
        var numbers = this.get_numbers();
        var numbers_string = numbers.join(',');

        var state = {
            //mode: 'liveview',
            context: 'viewer',
            project: projectname,
            query: undefined,
            //datasource: 'review',
            numberlist: numbers_string,
        };

        _(state).extend(more);

        return state;

    },

    share_email_params: function() {

        var projectname = navigatorApp.project.get('name');
        var url = navigatorApp.permalink.make_uri(this.get_view_state({project: 'via-email'}));

        var numbers = this.get_numbers();
        var numbers_count = numbers.length;

        var basket_csv = this.csv_list();
        var basket_stars = this.unicode_stars_list_email();

        var subject = _.template('Shared <%= count %> patent numbers through project "<%= projectname %>" at <%= date %>')({
            count: numbers_count,
            date: now_iso_human(),
            projectname: projectname,
        });

        var body_tpl = _.template($('#basket-mail-template').html().trim());
        var body = body_tpl({
            subject: subject,
            basket_plain: numbers.join('\n'),
            basket_csv: basket_csv.join('\n'),
            basket_stars: basket_stars.join('\n'),
            url: url,
        });

        var data = {
            subject: '[IPSUITE] ' + subject,
            body: body,
        };

        return data;
    },

    get_numberlist_url: function() {
        if (this.empty()) {
            return;
        }
        var url = navigatorApp.permalink.make_uri(this.get_view_state());
        return url;
    },

    get_numberlist_url_liveview: function(ttl) {
        if (this.empty()) {
            return;
        }
        return navigatorApp.permalink.make_uri_opaque(this.get_view_state({mode: 'liveview', datasource: 'review'}), {ttl: ttl});
    },

});


// A single document entry within a basket.
const BasketEntryModel = Backbone.RelationalModel.extend({

    sync: Backbone.localforage.sync('BasketEntry'),

    defaults: {
        number: undefined,
        timestamp: undefined,
        // 2015-12-22: stop storing "title" attributes
        //title: undefined,
        score: undefined,
        dismiss: undefined,
        seen: undefined,
        // TODO: link to QueryModel
        //query: undefined,
    },

    initialize: function() {
        //console.log('BasketEntryModel.initialize');
    },
});

// Backbone-relational creates a plain Backbone.Collection for the `entries`
// relation by default. localforage-backbone then tries to persist the
// collection references through its default sync method, which has no
// localforage namespace, so it writes under an `undefined` key.
const BasketEntryCollection = Backbone.Collection.extend({

    sync: Backbone.localforage.sync('BasketEntryCollection'),
    model: BasketEntryModel,

});

Backbone.Relational.store.addModelScope({
    BasketModel: BasketModel,
    BasketEntryModel: BasketEntryModel,
    BasketEntryCollection: BasketEntryCollection,
});


// Renders basket controls and owns the collection editor panel.
export const BasketView = View.extend({

    template: require('./basket.html'),

    initialize: function() {
        //console.log('BasketView.initialize');
        this.listenTo(this.model, "change", this.render);
        this.setup_editor();
    },

    dispose_popovers: function() {
        $(this.el).find('.btn-popover').each(function() {
            var instance = bootstrap.Popover.getInstance(this);
            instance && instance.dispose();
        });
    },

    onBeforeRender: function() {
        this.dispose_popovers();
    },

    onBeforeDestroy: function() {
        this.dispose_popovers();
        this.dispose_editor();
    },

    setup_editor: function() {
        // Mount the collection editor into its dedicated workspace pane.
        if (this.editorView) {
            return;
        }
        var container = $('#basket-editor-panel');
        if (!container.length) {
            console.warn('Collection editor container not available.');
            return;
        }
        var entries = this.model.get('entries');
        if (!entries) {
            console.warn('Collection entries not available.');
            return;
        }
        this.editorView = new BasketEditorView({
            model: this.model,
            collection: entries,
        });
        this.editorRegion = new Region({el: container[0]});
        this.editorRegion.show(this.editorView);
    },

    dispose_editor: function() {
        if (!this.editorRegion) {
            return;
        }
        this.editorRegion.destroy();
        delete this.editorRegion;
        delete this.editorView;
    },

    update_editor: function() {
        // Keep the editor in sync with the current project and collection.
        if (!this.editorView) {
            return;
        }
        this.editorView.update_summary();
    },

    prepare_editor: function() {
        // Refresh the editor when its workspace tab is activated.
        this.setup_editor();
        this.update_editor();
    },

    scroll_to_entry: function(number) {
        // Highlight a document in the editor after adding or rating it.
        this.editorView && this.editorView.scroll_to_entry(number);
    },

    submit_to_ship: function() {
        // Submit the current collection to the configured ship endpoint.
        var config = navigatorApp.options.config;
        var ship_url = config.get('ship-url');
        if (!ship_url) {
            return;
        }

        var numbers = this.model.get_numbers();
        var attributes = {
            method: 'post',
            action: ship_url,
            class: 'display-none',
        };
        var ship_frame = config.get('ship-frame');
        if (ship_frame) {
            attributes.target = ship_frame;
        }

        // The basket form has been dissolved, so submit a transient form
        // to retain the interface to third-party systems.
        var form = $('<form>', attributes);
        $('<input>', {
            type: 'hidden',
            name: config.get('ship-param') || 'payload',
        }).val(numbers.join('\n')).appendTo(form);
        form.appendTo('body');
        HTMLFormElement.prototype.submit.call(form[0]);
        form.remove();
    },

    // For GUI setup, it was suggested to use `onDomRefresh` instead of the `render` event.
    onDomRefresh: function() {
        this.setup_ui();
    },

    templateContext: {},

    setup_ui: function() {
        console.log('BasketView.setup_ui');

        // Bind basket actions, counters, editor, and popovers.
        var _this = this;

        // display number of entries in basket

        var entry_count = this.model.get_entries({'seen': false}).length;
        $('.basket-entry-count').text(entry_count);

        var seen_count = this.model.get_entries({'seen': true}).length;
        $('.basket-seen-count').text(seen_count);


        // only enable submit button, if ship url is given
        var ship_url = navigatorApp.options.config.get('ship-url');
        var $submit = $('#basket-submit-button');
        if (ship_url) {
            $submit.show();
        } else {
            $submit.hide();
        }

        // basket import
        $('#basket-import-button').off('click').on('click', function(e) {
            _this.future_premium_feature();
            return false;
        });

        // disable counter buttons, required to retain popover
        $('#basket-entry-count-button,#basket-seen-count-button').off('click').on('click', function(event) {
            event.preventDefault();
            event.stopPropagation();
        });

        // submit selected documents to origin or 3rd-party system
        $('#basket-submit-button').off('click').on('click', function(event) {
            event.preventDefault();
            if (_this.check_empty()) { return; }
            _this.submit_to_ship();
        });

        $(this.el).find('.btn-popover').each(function() {
            bootstrap.Popover.getOrCreateInstance(this, {animation: false});
        });
        this.editorView && $(this.editorView.el).find('.btn-popover').each(function() {
            bootstrap.Popover.getOrCreateInstance(this, {animation: false});
        });


        /*

        // wire display-results buttons
        $('#share-display-rated').off('click');
        $('#share-display-rated').on('click', function(e) {
            var modal = new ModalRegion({el: '#modal-area'});
            var basket_list_view = new BasketListView({});
            modal.show(basket_list_view);
        });
        $('#share-display-seen').off('click');
        $('#share-display-seen').on('click', function(e) {
            var modal = new ModalRegion({el: '#modal-area'});
            var basket_list_view = new BasketListView({'seen': true});
            modal.show(basket_list_view);
        });

        // share via mail
        $('#share-numberlist-email').off('click');
        $('#share-numberlist-email').on('click', function() {
            if (_this.check_empty()) { return; }
            var params = _this.model.share_email_params();
            var mailto_link = 'mailto:?' + jQuery.param(params).replace(/\+/g, '%20');
            //log('mailto_link:', mailto_link);
            $(this).attr('href', mailto_link);
        });

        // share via clipboard
         navigatorApp.ui.copy_to_clipboard('text/plain', function() {
            if (_this.check_empty()) { return; }
            var numbers = _this.model.get_numbers();
            return numbers.join('\n');
        }, {element: $('#share-numberlist-clipboard')});

        // share via url
        $('#share-numberlist-url').off('click');
        $('#share-numberlist-url').on('click', function() {
            if (_this.check_empty()) { return; }
            var url = navigatorApp.permalink.make_uri(_this.model.get_view_state());
            $(this).attr('target', '_blank');
            $(this).attr('href', url);
        });

        // share via url, with ttl
        $('#share-numberlist-url-ttl').off('click');
        $('#share-numberlist-url-ttl').on('click', function(e) {

            e.preventDefault();
            e.stopPropagation();

            if (_this.check_empty()) { return; }

            var anchor = this;
            navigatorApp.permalink.make_uri_opaque(_this.model.get_view_state({mode: 'liveview'})).then(function(url) {

                // v1: open url
                //$(anchor).attr('href', url);

                // v2: open permalink popover

                navigatorApp.permalink.popover_show(anchor, url, {
                    title: 'External document review',
                    intro:
                        '<small>' +
                            'This offers a link for external/anonymous users to review the collected documents. ' +
                            'It will just transfer the plain numberlist without any rating scores.' +
                        '</small>',
                    ttl: true,
                });

            });
        });

        // download zip archive of pdf documents
        $('#download-documents-pdf-archive').off('click');
        $('#download-documents-pdf-archive').on('click', function() {
            if (_this.check_empty()) { return; }
            var numberlist = navigatorApp.basketModel.get_numbers();
            //log('numberlist:', numberlist);
            $(this).attr('target', '_blank');
            $(this).attr('href', '/api/pdf/' + numberlist.join(','));
        });

        */

        // share via document transfer
        $('#share-documents-transfer').off('click');
        $('#share-documents-transfer').on('click', function() {
            _this.future_premium_feature();
        });


        // simple permalink
        $('.permalink-review-liveview').off('click');
        $('.permalink-review-liveview').on('click', function(e) {

            e.preventDefault();
            e.stopPropagation();

            // generate permalink uri and toggle popover
            var _button = this;
            navigatorApp.permalink.liveview_with_database_params().then(function(params) {

                // compute permalink
                var url = navigatorApp.permalink.make_uri(params);

                // show permalink overlay
                navigatorApp.permalink.popover_show(_button, url, {
                    intro:
                        '<small>' +
                            'This offers a persistent link to review the current project. ' +
                            'It will transfer the whole project structure including queries and basket content with rating scores.' +
                            '</small>',
                });

            });
        });

        // signed permalink with time-to-live
        $('.permalink-review-liveview-ttl').off('click');
        $('.permalink-review-liveview-ttl').on('click', function(e) {

            e.preventDefault();
            e.stopPropagation();

            // generate permalink uri and toggle popover
            var _button = this;
            navigatorApp.permalink.liveview_with_database_params().then(function(params) {

                // compute permalink
                navigatorApp.permalink.make_uri_opaque(params).then(function(url) {

                    // show permalink overlay
                    navigatorApp.permalink.popover_show(_button, url, {
                        intro:
                            '<small>' +
                                'This offers a link for external/anonymous users to review the current project. ' +
                                'It will transfer the whole project structure including queries and basket content with rating scores.' +
                                '</small>',
                        ttl: true,
                    });
                });

            });

        });

    },

    check_empty: function(options) {
        options = options || {};
        var verb = 'shared';
        if (options.kind == 'review') {
            verb = 'reviewed';
        } else if (options.kind == 'export') {
            verb = 'exported';
        }
        if (!options.icon) {
            options.icon = 'glyphicon-share';
        }
        if (this.model.empty(options)) {
            navigatorApp.ui.notify(
                "An empty collection can't be " + verb + ", please add some documents.",
                {type: 'warning', icon: options.icon + ' glyphicon-large'});
            return true;
        }
        return false;
    },

    future_premium_feature: function() {
        const dialog = new ConfirmationDialog({message: 'Available soon via subscription.'});
        return dialog.show();
    },

});

// Propagates basket changes back into document views.
const BasketController = MarionetteController.extend({

    initialize: function(options) {
        console.log('BasketController.initialize');
    },

    // backpropagate current basket entries into action state (rating, signal coloring, etc.)
    link_document: function(entry, number) {

        //log('link_document', entry, number);

        // Update basket view
        navigatorApp.basketView.render();

        // why do we have to access the global object here?
        // maybe because of the event machinery which dispatches to us?
        var numbers = navigatorApp.basketModel ? navigatorApp.basketModel.get_numbers() : [];
        //log('link_document numbers:', numbers);

        var checkbox_element = $('#chk-patent-number-' + number);
        var add_button_element = $('#add-patent-number-' + number);
        var remove_button_element = $('#remove-patent-number-' + number);
        var rating_widget = $('#rate-patent-number-' + number);
        var indicator_element = rating_widget.closest('.ops-collection-entry-heading');

        // number is not in basket, show "add" button
        if (!_(numbers).contains(number)) {
            checkbox_element && checkbox_element.prop('checked', false);
            add_button_element && add_button_element.show();
            remove_button_element && remove_button_element.hide();

            // clear rating widget
            rating_widget.raty('reload');

            // clear color indicators
            indicator_element.toggleClass('dismiss', false);
            indicator_element.toggleClass('score1', false);
            indicator_element.toggleClass('score2', false);
            indicator_element.toggleClass('score3', false);

        // number is already in basket, show "remove" button and propagate rating values
        } else {
            checkbox_element && checkbox_element.prop('checked', true);
            add_button_element && add_button_element.hide();
            remove_button_element && remove_button_element.show();

            // if we have a model, propagate "score" and "dismiss" values
            if (entry) {
                var score = entry.get('score');
                var dismiss = entry.get('dismiss');

                // a) to rating widget
                rating_widget.raty('score', score);
                rating_widget.raty('dismiss', dismiss);

                // b) to color indicator
                indicator_element.toggleClass('dismiss', Boolean(dismiss));
                indicator_element.toggleClass('score1', score == 1);
                indicator_element.toggleClass('score2', score == 2);
                indicator_element.toggleClass('score3', score == 3);

            }

        }

        // properly handle "seen" state
        // display document with full opacity if not marked as "seen"
        if (entry) {
            if (!entry.get('seen')) {
                navigatorApp.document_base.bright(rating_widget);
            }
        }

    },

});


// Shows a filtered numberlist from the basket.
export const BasketListView = GenericResultView.extend({

    initialize: function(options) {
        console.log('BasketListView.initialize');
        this.options = options;
        this.message_more = '';
    },

    setup_data: function(data) {

        var numberlist = data;

        var numberlist_string = numberlist.join('\n');

        // transfer to textarea
        $('#result-content').val(numberlist_string);

        this.setup_numberlist_buttons(numberlist);
        this.hide_button_to_basket();

    },

    start: function() {

        this.indicate_activity(true);
        this.user_message('Computing results, please stand by. &nbsp; <i class="spinner glyphicon glyphicon-refresh glyphicon-spin"></i>', 'info');

        var response = navigatorApp.basketModel.get_numbers(this.options);

        // transfer data
        this.setup_data(response);

        // notify user
        this.indicate_activity(false);
        var length = NaN;
        if (_.isArray(response)) {
            length = response.length;
        }
        if (_.isObject(response)) {
            length = Object.keys(response).length;
        }
        var message = length + ' collection item(s).';
        if (this.message_more) {
            message += this.message_more;
        }
        this.user_message(message, 'success');

    },

});


// Configures the rating widget for document entries.
const RatingController = MarionetteController.extend({

    initialize: function(options) {
        console.log('RatingController.initialize');
    },

    setup_ui: function(options) {

        console.log('Setup rating widget');
        $('.rating-widget').raty('destroy');
        $('.rating-widget').each(function() {
            setup_rating_widget(this, {action: options.callback});
        });

    },


});

// setup component
navigatorApp.on("before:start", function(options) {

    this.basketController = new BasketController();
    this.rating = new RatingController();

    // Special bootstrap handling for datasource=review:
    // This activates the review after both the application
    // and the basket signal readyness.
    this.listenTo(this, 'application:ready', function() {
        if (this.options.config.get('datasource') === 'review') {
            this.listenToOnce(this, 'basket:activated', function(basket) {
                $.when(basket.init_from_query()).then(function() {
                    basket.review();
                });
            });
        }
    });

    this.register_component('basket');

});
