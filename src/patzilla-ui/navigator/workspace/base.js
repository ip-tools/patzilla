// -*- coding: utf-8 -*-
// (c) 2026 Andreas Motl <andreas.motl@ip-tools.org>
'use strict';

import {MarionetteController} from "patzilla.lib.marionette";

/**
 * Shared tab behavior for the project and organization workspaces.
 *
 * Subclasses provide a root selector, a tab-to-pane map, and may override
 * ``activate`` to prepare or run the action associated with a tab.
 */
export const WorkspaceTabsController = MarionetteController.extend({

    // Scope selectors to the workspace root so both workspaces can coexist.
    root: '.workspace',
    tab_selector: '[data-workspace-tab]',
    tab_attribute: 'data-workspace-tab',
    pane_selector: '.workspace-pane',

    initialize: function(options) {
        options = options || {};
        this.root = options.root || this.root;
        this.tab_selector = options.tab_selector || this.tab_selector;
        this.tab_attribute = options.tab_attribute || this.tab_attribute;
        this.active_tab = options.tab || this.active_tab;

        this.listenTo(navigatorApp, 'application:boot', this.setup_ui);
    },

    tabs: function() {
        return $(this.root).find(this.tab_selector);
    },

    setup_ui: function() {
        var _this = this;

        // Bind tab clicks once the application layout is available.
        this.tabs().off('click.workspace').on('click.workspace', function(event) {
            event.preventDefault();
            _this.activate($(this).attr(_this.tab_attribute));
        });

        // Support keyboard navigation between tabs.
        this.tabs().off('keydown.workspace').on('keydown.workspace', function(event) {
            var key = event.key;
            if (!_(['ArrowLeft', 'ArrowRight', 'Home', 'End']).contains(key)) {
                return;
            }

            event.preventDefault();
            event.stopPropagation();
            var tabs = _this.tabs().filter(':visible');
            var current = tabs.index(this);
            var length = tabs.length;
            var candidates = [];

            if (key === 'Home') {
                for (var index = 0; index < length; index++) candidates.push(index);
            } else if (key === 'End') {
                for (var index = length - 1; index >= 0; index--) candidates.push(index);
            } else {
                var direction = key === 'ArrowRight' ? 1 : -1;
                for (var offset = 1; offset <= length; offset++) {
                    candidates.push((current + direction * offset + length) % length);
                }
            }

            // Skip tabs whose action cannot activate, keeping focus and marker aligned.
            for (var i = 0; i < candidates.length; i++) {
                var candidate = tabs.eq(candidates[i]);
                if (_this.activate(candidate.attr(_this.tab_attribute))) {
                    candidate.trigger('focus');
                    return;
                }
            }

            // Restore focus when no other tab can be activated.
            _this.tabs().filter('.active').trigger('focus');
        });

        this.show(this.active_tab);
    },

    /**
     * Activate a workspace tab or run its associated action.
     */
    activate: function(name) {
        this.show(name);
        return true;
    },

    /**
     * Display the pane associated with the given tab name.
     */
    show: function(name) {
        var pane = this.panes[name];
        if (!pane) {
            console.warn('Unknown workspace tab:', name);
            return;
        }

        this.active_tab = name;
        var _this = this;
        var root = $(this.root);

        root.find(this.tab_selector).each(function() {
            var selected = $(this).attr(_this.tab_attribute) === name;
            $(this)
                .toggleClass('active', selected)
                .attr('aria-selected', selected ? 'true' : 'false')
                .attr('tabindex', selected ? 0 : -1);
        });

        root.find(this.pane_selector).each(function() {
            var selected = this.id === pane;
            if (!selected && $.contains(this, document.activeElement)) {
                document.activeElement.blur();
            }
            $(this).prop('hidden', !selected).toggleClass('active', selected);
        });
    },

});
