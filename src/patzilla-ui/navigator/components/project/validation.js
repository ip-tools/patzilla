// -*- coding: utf-8 -*-
// (c) 2026 Andreas Motl <andreas.motl@ip-tools.org>
'use strict';

/**
 * Validate project names for creation and renaming.
 */
export function project_name_validation_error(collection, projectname) {
    if (!projectname) {
        return 'Project name must not be empty.';
    }

    if (!collection) {
        return 'Project storage is not available.';
    }

    var duplicate = _.find(collection.models, function(project) {
        return project.get('name') === projectname;
    });
    if (duplicate) {
        return 'Project name already exists.';
    }
}
