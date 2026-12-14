// -*- coding: utf-8 -*-
// (c) 2013-2018 Andreas Motl <andreas.motl@ip-tools.org>
'use strict';

import {View} from 'marionette';
const Grid = require('split-grid').default;

export const MainView = View.extend({

    template: require('./root.html'),
    regions: {
        header: "#header-region",
        content: "#content-region",
        footer: "#footer-region",
    },

    initialize: function() {
        log('MainView::initialize');
    },

    onRender: function() {
        log("MainView::onRender");

        // Select between regular vs. vendor-specific header and content variants
        var header_layout = navigatorApp.options.theme.get('ui.header_layout');
        var content_layout = navigatorApp.options.theme.get('ui.content_layout');

        if (header_layout == 'wide') {
            this.showChildView('header', new WideHeaderView());
        } else {
            this.showChildView('header', new HeaderView());
        }

        if (content_layout == 'grid') {
            this.showChildView('content', new GridContentView());
        } else {
            this.showChildView('content', new ContentView());
        }

        // Select footer view
        this.showChildView('footer', new FooterView());
    },

    templateContext: {},

    onDomRefresh: function() {
        log('MainView::onDomRefresh');
    },

});

const ContentView = View.extend({
    template: require('./content.html'),
    initialize: function() {
        //log('ContentView::initialize');
        this.templateContext.config = navigatorApp.options.config;
    },
    templateContext: {},
});

const GridContentView = View.extend({
    template: require('./content_grid.html'),
    initialize: function() {
        //log('GridContentView::initialize');
        this.templateContext.config = navigatorApp.options.config;
    },
    templateContext: {},
    onRender: function() {
        //log('GridContentView::onRender');

        // Setup Grid
        // https://split.js.org/
        // https://github.com/nathancahill/split/tree/master/packages/split-grid
        var gutter = $(".gutter")[0];
        const grid = new Grid({
            columnGutters: [{
                track: 1,
                element: gutter,
            }],
        });
        //log('GridContentView::onRender grid:', grid);

    },
    onDomRefresh: function() {
        //log('GridContentView::onDomRefresh');
    },
});

const MenuView = View.extend({
    template: require('./menu.html'),
    tagName: 'span',
    initialize: function() {
        this.listenTo(navigatorApp, 'project:ready', this.update_create_project_state);
    },
    onRender: function() {
        this.setup_ui();
        this.update_create_project_state();
    },
    setup_ui: function() {
        // Bind directly so stopping propagation prevents x-editable from
        // immediately closing the project name editor opened below.
        $(this.el).find('#project-create-button')
            .off('click.project-create')
            .on('click.project-create', function(event) {
                event.preventDefault();
                event.stopPropagation();

                var dropdown_menu = $(this).parents('.dropdown-menu');
                var dropdown_toggle = dropdown_menu.siblings('[data-bs-toggle="dropdown"]')[0];
                dropdown_toggle && bootstrap.Dropdown.getOrCreateInstance(dropdown_toggle).hide();

                if (!navigatorApp.projectChooserView) {
                    return;
                }
                navigatorApp.projectChooserView.start_create_project();
            });
    },
    update_create_project_state: function() {
        // The chooser is created asynchronously after the project store loads.
        var available = Boolean(navigatorApp.projectChooserView);
        $(this.el).find('#project-create-button')
            .toggleClass('disabled', !available)
            .attr('aria-disabled', available ? 'false' : 'true')
            .attr('tabindex', available ? 0 : -1);
    },
    /*
    templateContext: {
        component_enabled: navigatorApp.component_enabled;
    },
    */
});

const HeaderView = View.extend({

    regions: {
        menu: "#menu-region",
    },
    template: require('./header.html'),

    initialize: function() {
        //log('HeaderView::initialize');
    },

    templateContext: function() {
        return {
            config: navigatorApp.options.config.attributes,
            theme: navigatorApp.options.theme.attributes,
        };
    },

    onRender: function() {
        //log('HeaderView::onRender');
        this.showChildView('menu', new MenuView());
    },

    onDomRefresh: function() {
        //log('HeaderView::onDomRefresh');
    },

});


const WideHeaderView = View.extend({

    regions: {
        menu: "#menu-region",
    },

    initialize: function() {
        //log('WideHeaderView::initialize');
        this.config = this.templateContext.config;
        this.theme = this.templateContext.theme;
    },

    //template: require('./header.html'),

    template: function(model) {
        //log('WideHeaderView::template');
        var header_wide = require('./header_wide.html');
        return header_wide(model);
    },

    templateContext: function() {
        return {
            config: navigatorApp.options.config.attributes,
            theme: navigatorApp.options.theme.attributes,
        };
    },

    onRender: function() {
        //log('WideHeaderView::onRender');
        this.showChildView('menu', new MenuView());
    },

    onDomRefresh: function() {
        //log('HeaderView::onDomRefresh');
    },

});


const FooterView = View.extend({

    template: require('./footer.html'),

    initialize: function() {
        //log('FooterView::initialize');
        this.config = this.templateContext.config = navigatorApp.options.config;
    },

    templateContext: function() {
        return {
            config: navigatorApp.options.config.attributes,
            theme: navigatorApp.options.theme.attributes,
        };
    },

    onDomRefresh: function() {
        //log('FooterView::onDomRefresh');
    },

});
