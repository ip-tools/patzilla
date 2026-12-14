// -*- coding: utf-8 -*-
// (c) 2026 Andreas Motl <andreas.motl@ip-tools.org>
'use strict';

import {View} from 'marionette';
import {project_name_validation_error} from "patzilla.navigator.components.project/project";

require('patzilla.navigator.components.storage');
var slugify = require('slugify');


// Renders the project settings panel and binds its handlers.
export const SettingsView = View.extend({

    template: require('./settings.html'),

    initialize: function() {
        console.log('SettingsView.initialize');

        // Preserve an unfinished rename across unrelated model changes.
        this.rename_draft = undefined;

        this.listenTo(this.model, "change", this.render);
        this.listenTo(this, "render", this.setup_ui);
    },

    setup_ui: function() {
        console.log('SettingsView.setup_ui');

        var _this = this;

        // Rename the project from the settings panel.
        var rename_input = $(this.el).find('#project-settings-name');
        var rename_button = $(this.el).find('#project-rename-button');

        // Restore the draft when the view is re-rendered for another change.
        var rename_value = this.rename_draft !== undefined ?
            this.rename_draft : (this.model.get('name') || '');
        rename_input.val(rename_value);
        rename_input.off('input.rename').on('input.rename', function() {
            _this.rename_draft = $(this).val();
        });

        function set_rename_error(message) {
            // Query again, because a model change may have re-rendered the view.
            var input = $(_this.el).find('#project-settings-name');
            var error = $(_this.el).find('#project-rename-error');
            error.text(message || '');
            input.toggleClass('is-invalid', Boolean(message));
        }

        function rename_project() {
            var projectname = $.trim(rename_input.val());
            if (projectname === _this.model.get('name')) {
                set_rename_error('');
                return;
            }

            var error = project_name_validation_error(_this.collection, projectname);
            if (error) {
                set_rename_error(error);
                rename_input.trigger('focus');
                return;
            }

            // Keep the draft visible until persistence has been verified.
            var previous_name = _this.model.get('name');
            _this.rename_draft = projectname;
            _this.model.save({name: projectname}, {
                success: function() {
                    if (_this.model !== navigatorApp.project) {
                        return;
                    }
                    // The storage adapter may swallow write errors; verify.
                    _this.model.fetch({
                        success: function() {
                            if (_this.model !== navigatorApp.project) {
                                return;
                            }
                            if (_this.model.get('name') === projectname) {
                                // Do not discard newer edits typed during readback.
                                if (_this.rename_draft === projectname) {
                                    _this.rename_draft = undefined;
                                }
                                set_rename_error('');
                                navigatorApp.ui.notify(
                                    'Project renamed to "' + projectname + '".',
                                    {type: 'success', icon: 'glyphicon-edit'});
                            } else {
                                set_rename_error('Could not rename project.');
                            }
                        },
                        error: function() {
                            // The write may have succeeded; do not roll back here.
                            if (_this.model !== navigatorApp.project) {
                                return;
                            }
                            set_rename_error('Could not verify project rename.');
                        },
                    });
                },
                error: function() {
                    if (_this.model !== navigatorApp.project) {
                        return;
                    }
                    _this.model.set('name', previous_name);
                    set_rename_error('Could not rename project.');
                },
            });
        }

        rename_button.off('click.rename').on('click.rename', function(event) {
            event.preventDefault();
            rename_project();
        });
        rename_input.off('keydown.rename').on('keydown.rename', function(event) {
            if (event.key === 'Enter') {
                event.preventDefault();
                rename_project();
            }
        });

        // Bind display mode and project actions.
        // Propagate checkbox state from data model to user interface.
        var mode_seen_checkbox = $(this.el).find('#mode-seen-fade');
        var mode_seen_user = this.model.get('mode_fade_seen');
        mode_seen_checkbox.prop('checked', Boolean(mode_seen_user));

        // Persist the "Fade seen documents" feature setting.
        mode_seen_checkbox.off('change.fade-seen').on('change.fade-seen', function() {
            var mode_seen_ui = $(this).prop('checked');
            _this.model.set('mode_fade_seen', mode_seen_ui);
            _this.model.save();

            if (!mode_seen_ui) {
                navigatorApp.document_base.bright('.ops-collection-entry');
            }
        });


        // bind project action buttons
        var delete_button = $(this.el).find('#project-delete-button');
        delete_button.off('click');
        delete_button.on('click', function(e) {

            var projectname = _this.model.get('name');
            navigatorApp.ui.confirm('This will delete the current project "' + projectname + '". Are you sure?').then(function() {

                _this.model.destroy({success: function() {

                    navigatorApp.ui.notify(
                        'Project "' + _this.model.get('name') + '" deleted.',
                        {type: 'success', icon: 'glyphicon-trash'});

                    // select the next available project
                    var selected = _this.collection.sortByField('modified', 'desc').first();
                    if (selected) {
                        var projectname = selected.get('name');
                        navigatorApp.trigger('project:load', projectname);

                    // if no project is left, autocreate the canonical one (named by current date) again
                    } else {

                        // HACK: aid in destroying a freshly created BasketModel
                        navigatorApp.basketModel.destroy();
                        delete navigatorApp.basketModel;

                        var projectname = navigatorApp.options.config._originalAttributes.project;
                        navigatorApp.options.config.set('project', projectname);

                        navigatorApp.trigger('projects:initialize');

                        // notify user about the completed action
                        navigatorApp.ui.notify(
                            'Project "' + _this.model.get('name') + '" deleted.<br/>Recreated default project.',
                            {type: 'success', icon: 'glyphicon-trash'});

                    }
                }});

            });
        });

        // Import database from file.
        // https://developer.mozilla.org/en-US/docs/Using_files_from_web_applications
        $('#project-import-file').off('change');
        $('#project-import-file').on('change', function(e) {
            e.stopPropagation();
            e.preventDefault();

            var element = this;

            // Deactivate project / windows.onfocus.
            // Otherwise, the default project (e.g. "ad-hoc") would be recreated almost instantly.
            navigatorApp.project_deactivate();

            // Open file dialog.
            $.when(navigatorApp.storage.open_json_file(element)).then(function(payload) {

                // Import database payload.
                $.when(navigatorApp.storage.dbimport('project', payload)).then(function() {

                    // Reload environment.
                    $(element).trigger('import:ready');
                });
            });

        });


        $(this.el).find('#project-import-button').off();
        $(this.el).find('#project-import-button').on('click', function(e) {

            navigatorApp.storage.confirm_load_data().then(function() {

                // Event handler for "import ready"
                $('#project-import-file').off('import:ready');
                $('#project-import-file').on('import:ready', function(e) {
                    setTimeout(function() {
                        window.location.reload();
                    }, 750);
                });

                // Start import by displaying file dialog.
                navigatorApp.project_deactivate();
                $('#project-import-file').trigger('click');

            });

        });

        $(this.el).find('#project-export-button').off();
        $(this.el).find('#project-export-button').on('click', function(e) {

            e.stopPropagation();
            e.preventDefault();
            var popover = bootstrap.Popover.getInstance(this);
            popover && popover.hide();

            _this.export_file(_this.model.get('id'));

        });

    },

    export_file: function(project_id) {
        // Export the active project and its related records as JSON.
        var _this = this;
        navigatorApp.storage.dump().then(function(backup) {
            var project_data = _this.export_get_project(backup, project_id);
            backup.database = project_data.database;
            backup.metadata.description = 'IP Navigator Project';
            backup.metadata.type = 'patzilla.navigator.project';
            var project_slug = slugify(project_data.name);
            navigatorApp.storage.export_json_file('ip-navigator-project_' + project_slug, backup);
        });
    },

    export_get_project: function(backup, project_id) {

        // Collect project, query, basket, and comment records from a database dump.
        var mkitem = function(key, value) {
            var item = {};
            item[key] = value;
            return item;
        };

        var items = [];

        // Project index.
        var project_key = 'Project/' + project_id;
        items.push(mkitem("Project", [project_key]));

        // Project.
        var database = backup.database;
        var project = database[project_key];
        items.push(mkitem(project_key, project));

        // Query.
        _.each(project.queries, function(entry) {
            var query_key = 'Query/' + entry;
            var query = database[query_key];
            items.push(mkitem(query_key, query));
        });

        // Basket.
        var basket_key = 'Basket/' + project.basket;
        var basket = database[basket_key];
        items.push(mkitem(basket_key, basket));

        // BasketEntry
        _.each(basket.entries, function(entry) {
            var basket_entry_key = 'BasketEntry/' + entry;
            var basket_entry = database[basket_entry_key];
            items.push(mkitem(basket_entry_key, basket_entry));
        });

        // Scan for comments.
        var comment_index = [];
        _.each(database, function(comment, key) {
            if (_.string.startsWith(key, 'Comment/')) {
                if (comment.project == project_id) {
                    items.push(mkitem(key, comment));
                    comment_index.push(key);
                }
            }
        });
        items.push(mkitem("Comment", comment_index));

        var result = {
            database: items,
            project: project,
            name: project.name,
        };

        return result;

    },

});
