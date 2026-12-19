// -*- coding: utf-8 -*-
// (c) 2026 Andreas Motl <andreas.motl@ip-tools.org>
'use strict';

import moment from "moment";
import {WorkspaceTabsController} from "patzilla.navigator.workspace.base";
import {project_name_validation_error} from "patzilla.navigator.components.project/validation";

const project_list_template = require('./project-list.html');

/**
 * Controls the organization workspace for project discovery and database
 * housekeeping.
 */
const OrganizationWorkspaceController = WorkspaceTabsController.extend({

    root: '#organization-workspace',
    tab_selector: '[data-organization-tab]',
    tab_attribute: 'data-organization-tab',

    // Tabs which are backed by a content pane.
    panes: {
        overview: 'organization-workspace-pane-overview',
        repositories: 'organization-workspace-pane-repositories',
        settings: 'organization-workspace-pane-settings',
        'project-new': 'organization-workspace-pane-project-new',
    },

    initialize: function() {
        WorkspaceTabsController.prototype.initialize.call(this, {
            root: '#organization-workspace',
            tab: 'overview',
        });

        // Refresh project listings when the project store changes.
        this.listenTo(navigatorApp, 'project:ready', this.refresh);
        this.listenTo(navigatorApp, 'project:changed', this.refresh);
    },

    setup_ui: function() {
        WorkspaceTabsController.prototype.setup_ui.call(this);
        this.bind_actions();
        this.refresh();
    },

    bind_actions: function() {
        var _this = this;
        var root = $(this.root);

        // Project discovery and creation actions.
        root.off('.organization');
        root.on('click.organization', '[data-organization-action="new-project"]', function(event) {
            event.preventDefault();
            _this.open_create_project();
        });
        root.on('click.organization', '[data-organization-action="cancel-project"]', function(event) {
            event.preventDefault();
            _this.show('repositories');
        });
        root.on('click.organization', '[data-project-open]', function(event) {
            event.preventDefault();
            _this.open_project($(this).attr('data-project-open'));
        });

        // Create the project from the dedicated page.
        root.on('submit.organization', '#organization-project-form', function(event) {
            event.preventDefault();
            _this.create_project();
        });
        root.on('input.organization', '#organization-project-name', function() {
            _this.set_create_error('');
        });
    },

    /**
     * Display the dedicated "Create a new project" page.
     */
    open_create_project: function() {
        if (!navigatorApp.projects) {
            navigatorApp.ui.notify('Project subsystem not started.', {type: 'warning'});
            return;
        }

        this.show('project-new');

        var input = $(this.root).find('#organization-project-name');
        input.val('').removeClass('is-invalid');
        this.set_create_error('');
        input.trigger('focus');
    },

    /**
     * Create a project after validating its name.
     */
    create_project: function() {
        var input = $(this.root).find('#organization-project-name');
        var projectname = $.trim(input.val());

        var error = project_name_validation_error(navigatorApp.projects, projectname);
        if (error) {
            this.set_create_error(error);
            input.addClass('is-invalid').trigger('focus');
            return;
        }

        // Leave the create page and show the freshly activated project.
        this.show('repositories');
        navigatorApp.trigger('workspace:show', 'project');
        navigatorApp.trigger('project:load', projectname);
        navigatorApp.ui.notify(
            'Project "' + projectname + '" created.',
            {type: 'success', icon: 'glyphicon-plus'});
    },

    set_create_error: function(message) {
        $(this.root).find('#organization-project-error').text(message || '');
    },

    /**
     * Switch to the selected project in the project workspace.
     */
    open_project: function(projectname) {
        if (!projectname) {
            return;
        }
        navigatorApp.trigger('workspace:show', 'project');
        navigatorApp.trigger('project:load', projectname);
    },

    show: function(name) {
        WorkspaceTabsController.prototype.show.call(this, name);

        // The create page replaces the tabbed overview.
        $(this.root).toggleClass('workspace-creating', name === 'project-new');
    },

    /**
     * Render project counts and lists from the project store.
     */
    refresh: function() {
        this.bind_projects();

        var root = $(this.root);
        var organization = navigatorApp.options.config.get('context');
        root.find('#organization-overview-name').text(organization);
        root.find('#organization-settings-name').val(organization);

        var projects = navigatorApp.projects ? navigatorApp.projects.models : [];
        var rows = _.map(projects, function(project) {
            var modified = project.get('modified');
            return {
                name: project.get('name'),
                modified: moment(modified).fromNow(),
                timestamp: moment(modified).valueOf() || 0,
            };
        });
        rows = _.sortBy(rows, 'timestamp').reverse();

        root.find('#organization-project-count').text(rows.length);
        root.find('#organization-overview-projects').html(
            project_list_template({projects: rows.slice(0, 5)}));
        root.find('#organization-repositories-projects').html(
            project_list_template({projects: rows}));
    },

    bind_projects: function() {
        var projects = navigatorApp.projects;
        if (!projects || projects === this.projects) {
            return;
        }

        if (this.projects) {
            this.stopListening(this.projects);
        }
        this.projects = projects;
        this.listenTo(projects, 'add remove change reset', this.refresh);
    },

});


// Setup component
navigatorApp.on("before:start", function(options) {
    this.organizationWorkspace = new OrganizationWorkspaceController();
});
