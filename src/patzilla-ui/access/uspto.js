// -*- coding: utf-8 -*-
// (c) 2014-2026 Andreas Motl <andreas.motl@ip-tools.org>
'use strict';

const {DatasourceSearch, DatasourceCrawler} = require("./base");

const USPTOSearch = DatasourceSearch.extend({
    url: '/api/uspto/published-data/search',
});

const USPTOCrawler = DatasourceCrawler.extend({

    crawler_limit: 10000,

    initialize: function(options) {
        log('USPTOCrawler.initialize');
        options = options || {};
        options.datasource = 'uspto';
        this.__proto__.constructor.__super__.initialize.apply(this, arguments);
    },

});

// Register data source adapter with application
navigatorApp.on("before:start", function(options) {
    this.register_datasource('uspto', {

        // The title used when referencing this data source to the user
        title: 'USPTO',

        // The data source adapter classes
        adapter: {
            search: USPTOSearch,
            crawl: USPTOCrawler,
        },

        // Settings for query builder
        querybuilder: {

            // Hotkey for switching to this data source
            hotkey: 'ctrl+shift+u',

            // Which additional extra fields can be queried for
            extra_fields: ['pubdate', 'appdate'],

            // Which placeholders to use for comfort form demo criteria
            placeholder: {
                patentnumber: 'single',
            },

            // Bootstrap color variant used for referencing this data source in a query history entry
            history_label_color: 'primary',

        },

    });
});
