// -*- coding: utf-8 -*-
// (c) 2014-2026 Andreas Motl <andreas.motl@ip-tools.org>
'use strict';

import {MarionetteController} from "patzilla.lib.marionette";

/**
 * Controls project workspace navigation for search, collection, export,
 * keywords, and project settings.
 */
const ProjectWorkspaceController = MarionetteController.extend({

    // Tabs which are backed by a content pane.
    panes: {
        search: 'project-workspace-pane-search',
        edit: 'project-workspace-pane-edit',
        review: 'project-workspace-pane-search',
        export: 'project-workspace-pane-export',
        keywords: 'project-workspace-pane-keywords',
        settings: 'project-workspace-pane-settings',
    },

    initialize: function() {
        this.active_tab = 'search';
        this.listenTo(navigatorApp, 'application:boot', this.setup_ui);

        // Keep search results visible when a search starts from another pane.
        this.listenTo(navigatorApp, 'search:before', function() {
            this.show('search');
        });
    },

    setup_ui: function() {
        var _this = this;

        // Only offer tabs whose subsystem is available.
        $('[data-workspace-tab="keywords"]').toggle(navigatorApp.component_enabled('keywords'));
        $('[data-workspace-tab="export"]').toggle(navigatorApp.component_enabled('export'));

        // Bind the workspace tabs once the application layout is available.
        $('[data-workspace-tab]').off('click.workspace').on('click.workspace', function(event) {
            event.preventDefault();
            _this.activate($(this).data('workspace-tab'));
        });

        // Let the header search action jump back to the search pane.
        $('.header-search').off('click.workspace').on('click.workspace', function(event) {
            event.preventDefault();
            _this.activate('search');
        });

        // Support keyboard navigation between tabs.
        $('[data-workspace-tab]').off('keydown.workspace').on('keydown.workspace', function(event) {
            var key = event.key;
            if (!_(['ArrowLeft', 'ArrowRight', 'Home', 'End']).contains(key)) {
                return;
            }

            event.preventDefault();
            event.stopPropagation();
            var tabs = $('[data-workspace-tab]').filter(':visible');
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
                if (_this.activate(candidate.data('workspace-tab'))) {
                    candidate.trigger('focus');
                    return;
                }
            }

            // Restore focus when no other tab can be activated.
            $('[data-workspace-tab].active').trigger('focus');
        });

        this.show(this.active_tab);
    },

    /**
     * Activate a workspace tab or run its associated action.
     */
    activate: function(name) {
        if (name === 'review') {
            return this.review();
        }

        // The export panel measures its widgets, so display it first.
        if (name === 'export') {
            if (!this.check_export()) {
                return false;
            }
            this.show(name);
            this.prepare_export();
            return true;
        }

        // Prepare components before displaying their pane.
        if (name === 'keywords' && !this.prepare_keywords()) {
            return false;
        }

        this.show(name);

        if (name === 'edit') {
            this.prepare_edit();
        }
        return true;
    },

    /**
     * Display the pane associated with the given tab.
     */
    show: function(name) {
        var pane = this.panes[name];
        if (!pane) {
            console.warn('Unknown workspace tab:', name);
            return;
        }

        this.active_tab = name;

        $('[data-workspace-tab]').each(function() {
            var selected = $(this).data('workspace-tab') === name;
            $(this)
                .toggleClass('active', selected)
                .attr('aria-selected', selected ? 'true' : 'false')
                .attr('tabindex', selected ? 0 : -1);
        });

        $('.workspace-pane').each(function() {
            var selected = this.id === pane;
            if (!selected && $.contains(this, document.activeElement)) {
                document.activeElement.blur();
            }
            $(this).prop('hidden', !selected).toggleClass('active', selected);
        });

        // Review reuses the result pane without its search controls.
        $('.workspace').toggleClass('workspace-review', name === 'review');
    },

    /**
     * Run the review action for the current collection and display its results.
     */
    review: function() {
        var basketView = navigatorApp.basketView;
        if (!basketView) {
            navigatorApp.ui.notify('Collection subsystem not started.', {type: 'warning'});
            return false;
        }

        if (basketView.check_empty({kind: 'review', icon: 'glyphicon-indent-left', seen: false})) {
            // Keep the current tab so stale search results are not shown as Review.
            return false;
        }

        navigatorApp.metadata.resetSomeDefaults(['pagination_current_page', 'page_size']);
        basketView.model.review();
        this.show('review');
        return true;
    },

    prepare_edit: function() {
        var basketView = navigatorApp.basketView;
        if (!basketView) {
            return;
        }
        basketView.prepare_editor();
    },

    check_export: function() {
        if (!navigatorApp.component_enabled('export')) {
            navigatorApp.ui.notify('Export feature not enabled.', {type: 'warning', icon: 'glyphicon-save'});
            return false;
        }
        if (!navigatorApp.project || !navigatorApp.basketModel) {
            navigatorApp.ui.notify('Project subsystem not started.', {type: 'warning'});
            return false;
        }
        var basketView = navigatorApp.basketView;
        if (basketView && basketView.check_empty({kind: 'export'})) {
            return false;
        }
        return true;
    },

    prepare_export: function() {
        if (!navigatorApp.exporter) {
            navigatorApp.ui.notify('Export subsystem not started.', {type: 'warning'});
            return false;
        }
        return navigatorApp.exporter.prepare_panel();
    },

    prepare_keywords: function() {
        if (!navigatorApp.keywords) {
            navigatorApp.ui.notify('Keywords subsystem not started.', {type: 'warning'});
            return false;
        }
        return navigatorApp.keywords.open_editor();
    },

});


// Setup component
navigatorApp.on("before:start", function(options) {
    this.projectWorkspace = new ProjectWorkspaceController();
});
