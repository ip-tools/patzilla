// -*- coding: utf-8 -*-
// (c) 2014-2026 Andreas Motl <andreas.motl@ip-tools.org>
'use strict';

import {WorkspaceTabsController} from "patzilla.navigator.workspace.base";

/**
 * Controls project workspace navigation for search, collection, export,
 * keywords, and project settings.
 */
const ProjectWorkspaceController = WorkspaceTabsController.extend({

    root: '#project-workspace',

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
        WorkspaceTabsController.prototype.initialize.call(this, {
            root: '#project-workspace',
            tab: 'search',
        });

        // Keep search results visible when a search starts from another pane.
        this.listenTo(navigatorApp, 'search:before', function() {
            navigatorApp.trigger('workspace:show', 'project');
            this.show('search');
        });
    },

    setup_ui: function() {
        var _this = this;

        // Only offer tabs whose subsystem is available.
        this.tabs().filter('[data-workspace-tab="keywords"]')
            .toggle(navigatorApp.component_enabled('keywords'));
        this.tabs().filter('[data-workspace-tab="export"]')
            .toggle(navigatorApp.component_enabled('export'));

        WorkspaceTabsController.prototype.setup_ui.call(this);

        // Let the header search action jump back to the search pane.
        $('.header-search').off('click.workspace').on('click.workspace', function(event) {
            event.preventDefault();
            _this.activate('search');
        });
    },

    /**
     * Activate a workspace tab or run its associated action.
     */
    activate: function(name) {
        // Any project action makes the project workspace visible.
        navigatorApp.trigger('workspace:show', 'project');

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

    show: function(name) {
        WorkspaceTabsController.prototype.show.call(this, name);

        // Review reuses the result pane without its search controls.
        $(this.root).toggleClass('workspace-review', name === 'review');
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
