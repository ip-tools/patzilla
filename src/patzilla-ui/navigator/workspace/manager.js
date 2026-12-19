// -*- coding: utf-8 -*-
// (c) 2026 Andreas Motl <andreas.motl@ip-tools.org>
'use strict';

import {MarionetteController} from "patzilla.lib.marionette";

/**
 * Switches between the project and organization workspaces and keeps the
 * header breadcrumb in sync.
 */
const WorkspaceManager = MarionetteController.extend({

    initialize: function() {
        this.active = 'project';
        this.listenTo(navigatorApp, 'workspace:show', this.show_workspace);
        this.listenTo(navigatorApp, 'project:ready', this.update_header);
    },

    /**
     * Show either the organization or the project workspace.
     */
    show_workspace: function(name) {
        if (name !== 'project' && name !== 'organization') {
            console.warn('Unknown workspace:', name);
            return;
        }
        this.active = name;

        $('#project-workspace').prop('hidden', name !== 'project');
        $('#organization-workspace').prop('hidden', name !== 'organization');
        this.update_header();

        // Keep project discovery data current when entering the organization.
        if (name === 'organization' && navigatorApp.organizationWorkspace) {
            navigatorApp.organizationWorkspace.refresh();
        }
    },

    /**
     * Mark the active workspace in the organization/project breadcrumb.
     */
    update_header: function() {
        var organization = this.active === 'organization';
        $('#project-organization')
            .toggleClass('active', organization)
            .attr('aria-current', organization ? 'page' : null);
        $('#project-chooser-name')
            .toggleClass('active', !organization)
            .attr('aria-current', organization ? null : 'page');
    },

});


// Setup component
navigatorApp.on("before:start", function(options) {
    this.workspaceManager = new WorkspaceManager();
});
