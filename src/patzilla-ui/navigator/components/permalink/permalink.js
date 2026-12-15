// -*- coding: utf-8 -*-
// (c) 2014-2026 Andreas Motl <andreas.motl@ip-tools.org>
'use strict';

import $ from "jquery";
import {MarionetteController} from "patzilla.lib.marionette";
const {opaque_param} = require("patzilla.navigator.components.opaquelinks");
const {dataurl} = require("dataurl");

const PermalinkPlugin = MarionetteController.extend({

    initialize: function(options) {
        console.log('PermalinkPlugin.initialize');
    },

    setup_ui: function() {
        var _this = this;
    },

    dataurl: function() {
        // produce "data" url representation like "data:application/json;base64,ewogICAgImRhdGF..."
        var deferred = $.Deferred();
        navigatorApp.storage.dump().then(function(backup) {
            var payload = JSON.stringify(backup);
            var content = dataurl.format({data: payload, mimetype: 'application/json+lz-string', charset: 'utf-8'});
            return deferred.resolve(content);
        });
        return deferred.promise();
    },

    // Build query parameters from parameter object
    // TODO: refactor this elsewhere, e.g. some UrlBuilder?
    query_parameters: function(params) {

        params = params || {};

        // Clear parameters having empty values
        params = _.objRejectEmpty(params);

        // Prefer "numberlist" over "query" parameter
        if (params.numberlist && params.query) {
            delete params.query;
        }

        // Sort all parameters by key
        params = _.sortKeysBy(params);

        return params;
    },

    // Aggregate queryparameter-compatible data bunch reflecting the current view state
    // TODO: Refactor this elsewhere, e.g. some UrlBuilder?
    query_parameters_viewstate: function(options) {

        options = options || {};

        // Aggregate parameters comprising viewer state, currently a 4-tuple
        // See also config.js:history_pushstate

        // Add baseline parameters
        var config = navigatorApp.options.config;
        var state = {
            mode: config.get('mode'),
            context: config.get('context'),
            project: config.get('project'),
            datasource: config.get('datasource'),
        };

        // Add datasource and query expression
        _.extend(state, {
            datasource: navigatorApp.get_datasource(),
            query: navigatorApp.get_query().expression,
        });

        // Add search modifiers and more to viewstate
        if (!options.no_modifiers) {
            var metadata_params = navigatorApp.metadata.to_parameters();
            _.extend(state, metadata_params);
        }

        // Remove parameters which do not differ from their default
        _.each(state, function(value, key) {
            if (config._originalAttributes[key] == value) {
                delete state[key];
            }
        }, this);

        // Merge viewstate with current url parameters (former takes precedence)
        // and purge empty parameters before shipping
        var params_computed = this.query_parameters(state);

        return params_computed;
    },

    // build an url to self
    // TODO: refactor this elsewhere, e.g. some UrlBuilder?
    make_uri: function(params) {
        var baseurl = navigatorApp.options.config.get('baseurl');
        var permalink = baseurl + '?' + jQuery.param(this.query_parameters(params));
        return permalink;
    },

    // build an opaque parameter permalink with expiration
    make_uri_opaque: function(params, options) {
        var deferred = $.Deferred();
        var baseurl = this.get_baseurl_patentview();

        // compute opaque parameter variant of permalink parameters
        var params_computed = this.query_parameters(params);
        //log('params_computed:', params_computed);

        opaque_param(params_computed, options).then(function(params_opaque) {
            var permalink = baseurl + '?' + params_opaque;
            deferred.resolve(permalink);
        });

        return deferred.promise();
    },

    // TODO: Refactor to LinkMaker
    get_baseurl_patentview: function() {
        //log('config:', navigatorApp.options.config);
        var baseurl = navigatorApp.options.config.get('baseurl');

        // When generating review-in-liveview-with-ttl links on the main patentsearch
        // domain like "patentsearch.example.org" or "navigator.example.org",
        // let's view them on another view-only domain like
        // "patentview.example.org" or "viewer.example.org".
        // Otherwise, fall back to "patentview.ip-tools.io".
        var host = navigatorApp.options.config.get('request.host');
        if (_.string.contains(host, 'patentsearch')) {
            baseurl = baseurl.replace('patentsearch', 'patentview');
        } else if (_.string.contains(host, 'navigator')) {
            baseurl = baseurl.replace('navigator', 'viewer');
        } else if (_.string.contains(host, 'patbib')) {
            baseurl = baseurl.replace('patbib', 'patview');
        } else if (!_.string.contains(host, 'localhost')) {
            baseurl = baseurl.replace(host, 'patentview.ip-tools.io');
        }

        return baseurl;
    },

    popover_switch: function(element, content, options) {
        // destroy original popover and replace with permalink popover
        options = options || {};

        var popover = element;
        if (popover.data('amended')) return;

        popover.data('amended', true);
        var title = options.title || popover.attr('data-bs-content') || popover.data('content');

        // Replace a generic hover popover, if present, with the manual one.
        var existing = bootstrap.Popover.getInstance(popover[0]);
        existing && existing.dispose();

        new bootstrap.Popover(popover[0], {
            title: title,
            content: content,
            html: true,
            sanitize: false,
            placement: 'bottom',
            trigger: 'manual',
        });
    },

    // setup permalink popover
    popover_toggle: function(element, uri, options) {

        options = options || {};

        var popover_instance = bootstrap.Popover.getInstance(element[0]);
        if (!popover_instance) return;

        // Bootstrap displays popovers asynchronously. Register the setup
        // handler before toggling, and run it once the tip has been inserted.
        var _this = this;
        $(element).off('shown.bs.popover.permalink').one('shown.bs.popover.permalink', function() {
            var tip_id = element.attr('aria-describedby');
            var tip = tip_id && document.getElementById(tip_id);
            if (tip) {
                _this.popover_initialize(element, $(tip), uri, options);
            }
        });

        popover_instance.toggle();
    },

    popover_initialize: function(element, tip, uri, options) {

        options = options || {};

        if (uri) {

            // set the intro text
            if (options.intro) {
                tip.find('#permalink-popover-intro').html(options.intro);
            }

            // Set the uri
            tip.find('#permalink-uri-textinput').val(uri);

            // Open permalink on click
            tip.find('#permalink-open').off('click');
            tip.find('#permalink-open').on('click', function(e) {
                e.preventDefault();
                window.open(uri);
                var instance = bootstrap.Popover.getInstance(element[0]);
                instance && instance.toggle();
            });

            // Copy permalink to clipboard
            var copy_button = tip.find('#permalink-copy');
            navigatorApp.ui.copy_to_clipboard_bind_button('text/plain', uri, {
                element: copy_button[0],
                wrapper: this.el,
                callback: function() {
                    var instance = bootstrap.Popover.getInstance(element[0]);
                    instance && instance.toggle();
                },
            });

            // Apply more generic augmentations
            navigatorApp.ui.setup_text_tools();

        }

        // Focus permalink text input element and select text
        tip.find('#permalink-uri-textinput').trigger('select');

        // Show expiration/ttl message if desired
        var expiration = tip.find('#permalink-expiration');
        if (options.ttl && !_.isBoolean(options.ttl)) {
            var ttl_label = options.ttl.humanize(true);
            expiration.removeClass('d-none').find('#permalink-expiration-time').html(ttl_label);
        } else {
            expiration.addClass('d-none');
        }
    },

    popover_get_content: function() {
        return require('./permalink.html');
    },

    popover_show: function(element, url, options) {

        // switch from info popover (button not yet pressed) to popover offering the permalink uri
        this.popover_switch(element, this.popover_get_content, options);

        // show permalink overlay
        this.popover_toggle(element, url, options);

    },

    liveview_with_database_params: function() {

        var deferred = $.Deferred();

        // TODO: what about propagating the "context"?
        var projectname = navigatorApp.project.get('name');
        // TODO: use in future: var projectname = navigatorApp.options.config.get('project');

        var params = {
            mode: 'liveview',
            context: 'viewer',
            project: projectname,
            query: undefined,
            datasource: 'review',
        };
        this.dataurl().then(function(dataurl) {
            _(params).extend({
                database: dataurl,
            });
            deferred.resolve(params);
        });

        return deferred.promise();
    },

    serialize_params: function(params) {

        // Humanized URLs: Serialize specific lists as comma separated items, sorted by value
        var array_whitelist = ['modifiers'];
        _.each(params, function(value, key) {
            if (_.isArray(value) && _.contains(array_whitelist, key)) {
                value = value.sort().join(',');
            }
            params[key] = value;
        });

        // Serialize query parameters to query string
        return jQuery.param(this.query_parameters(params));
    },

});


// setup plugin
navigatorApp.on("before:start", function(options) {

    // offer this throughout the whole application
    this.permalink = new PermalinkPlugin();

    this.listenTo(this, 'application:ready', function() {
        this.permalink.setup_ui();
    });

    this.listenTo(this, 'results:ready', function() {
        this.permalink.setup_ui();
    });

});
