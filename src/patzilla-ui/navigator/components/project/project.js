// -*- coding: utf-8 -*-
// (c) 2014-2018 Andreas Motl <andreas.motl@ip-tools.org>
'use strict';

import moment from "moment";
import {View} from 'marionette';


// bootstrap-editable uses Font Awesome icons,
// so override with buttons from v3, to stick with Glyphicons.
require('x-editable-bs4/dist/bootstrap5-editable/js/bootstrap-editable');
require('x-editable-bs4/dist/bootstrap5-editable/css/bootstrap-editable');

// The Bootstrap 5 build of x-editable initializes itself on DOMContentLoaded,
// so defer configuring its form buttons until after that has happened.
function setup_editable_buttons() {
    if (!$.fn.editableform) {
        return false;
    }
    $.fn.editableform.buttons =
        '<button type="submit" class="btn btn-primary btn-sm editable-submit">' +
        '<i class="glyphicon glyphicon-ok"></i>' +
        '</button>' +
        '<button type="button" class="btn btn-secondary btn-sm editable-cancel">' +
        '<i class="glyphicon glyphicon-remove"></i>' +
        '</button>';
    return true;
}
if (!setup_editable_buttons()) {
    $(function() {
        window.setTimeout(setup_editable_buttons, 0);
    });
}

// Validate project names for creation and renaming.
export function project_name_validation_error(collection, projectname) {
    if (!projectname) {
        return 'Project name must not be empty.';
    }

    var duplicate = _.find(collection.models, function(project) {
        return project.get('name') === projectname;
    });
    if (duplicate) {
        return 'Project name already exists.';
    }
}

const QueryModel = Backbone.RelationalModel.extend({

    sync: Backbone.localforage.sync('Query'),

    defaults: {
        flavor: undefined,              // comfort, expert
        datasource: undefined,          // data source name
        query_data: undefined,          // comfort mode form dictionary
        query_expert: undefined,        // expert mode query expression and filter
        query_expression: undefined,    // expert mode query expression, deprecated
        created: undefined,
        result_count: undefined,
    },

    initialize: function() {
        console.log('QueryModel.initialize');
        // backbone-relational backward-compat
        if (!this.fetchRelated) this.fetchRelated = this.getAsync;
    },

    equals: function(obj) {
        var proplist = ['flavor', 'datasource', 'query_data', 'query_expert', 'query_expression'];
        var picked_this = _.pick(this.attributes, proplist);
        var picked_obj = _.pick(obj.attributes, proplist);
        var result = _.isEqual(picked_this, picked_obj);
        return result;
    },

});


const ProjectModel = Backbone.RelationalModel.extend({

    sync: Backbone.localforage.sync('Project'),
    //collection: ProjectCollection,

    relations: [
        {
            type: Backbone.HasOne,
            key: 'basket',
            relatedModel: 'BasketModel',
            //autoFetch: true,

            includeInJSON: Backbone.Model.prototype.idAttribute,

            reverseRelation: {
                type: Backbone.HasOne,
                key: 'project',
                // 'relatedModel' is automatically set to 'ProjectModel'
                includeInJSON: Backbone.Model.prototype.idAttribute,
            },

        },

        {
            type: Backbone.HasMany,
            key: 'queries',
            relatedModel: 'QueryModel',
            includeInJSON: Backbone.Model.prototype.idAttribute,

            // reverseRelation *must not* be defined for HasMany relationships, otherwise this will yield
            // empty collections unconditionally, especially after creating new parent objects
            /*
            reverseRelation: {
                type: Backbone.HasOne,
                key: 'project',
                // 'relatedModel' is automatically set to 'ProjectModel'
                includeInJSON: Backbone.Model.prototype.idAttribute,
            },
            */

        },

    ],

    defaults: {
        name: null,
        created: null,
        modified: null,
        mode_fade_seen: undefined,
    },

    // initialize model
    initialize: function() {
        console.log('ProjectModel.initialize', this);
        // backbone-relational backward-compat
        if (!this.fetchRelated) this.fetchRelated = this.getAsync;
    },

    record_query: function(search_info) {

        log('ProjectModel.record_query search_info:', search_info);

        var flavor = search_info.flavor;
        var datasource = search_info.datasource;

        if (!flavor || !datasource) {
            return;
        }

        var dirty = false;
        var _this = this;
        $.when(this.fetch_queries()).then(function() {
            var query_collection = _this.get('queries');
            query_collection = sortCollectionByField(query_collection, 'created', 'desc');
            var recent = query_collection.first();

            var query = new QueryModel({
                flavor: flavor,
                datasource: datasource,
                query_data: search_info.query_data,
                query_expert: search_info.query,
                query_expression: search_info.query.expression,
                created: now_iso(),
                result_count: search_info.result_count,
                //project: _this,
            });

            // don't record the same queries multiple times
            var equals = recent && query.equals(recent);
            if (!equals) {
                _this.history_add_query(query);
            } else {
                query.destroy();
            }

        });

    },

    history_add_query: function(query) {

        log('ProjectModel.record_query model:', query);

        var _this = this;
        query.save(null, {success: function() {
            var queries = _this.get('queries');
            queries.add(query);
            _this.save({'queries': queries}, {
                success: function() {
                    log('ProjectModel.record_query SUCCESS!');
                },
                error: function(error) {
                    log('ProjectModel.record_query ERROR!', error);
                },
            });
        }});

    },

    // automatically update "modified" field on save
    save: function(key, val, options) {
        // http://jstarrdewar.com/blog/2012/07/20/the-correct-way-to-override-concrete-backbone-methods/
        this.set('modified', now_iso());
        //this.set('modified', now_iso(), {silent: true});
        return Backbone.Model.prototype.save.call(this, key, val, options);
    },

    destroy: function(options) {
        var basket = this.get('basket');
        if (basket) {

            // Remove all basket entries
            var entries = [];
            basket.get('entries').each(function(entry) {
                entries.push(entry);
            });
            _.each(entries, function(entry) {
                entry.destroy();
            });

            // Remove basket
            basket.destroy();
        }

        // Remove project
        return Backbone.Model.prototype.destroy.call(this, options);
    },

    fetch_queries: function() {
        var main_deferred = $.Deferred();

        // Fetch associated QueryModel objects
        var _this = this;
        $.when(this.fetchRelated('queries')).then(function() {
            var query_collection = _this.get('queries');
            var deferreds = [];
            query_collection.each(function(query) {

                // prepare a deferred which will get resolved after successfully fetching an item from datastore
                var deferred = $.Deferred();
                deferreds.push(deferred.promise());

                query.fetch({
                    success: function() {
                        deferred.resolve(query);
                    },
                    error: function(error) {
                        deferred.resolve(query);
                    },
                });

            });

            $.when.apply($, deferreds).then(function() {
                main_deferred.resolve();
            });


        }).fail(function() {
            main_deferred.reject();
        });

        return main_deferred.promise();
    },

    get_queries: function() {

        var deferred = $.Deferred();

        // fetch query objects and sort descending by creation date
        var _this = this;
        $.when(_this.fetch_queries()).then(function() {
            var query_collection = _this.get('queries');
            query_collection = sortCollectionByField(query_collection, 'created', 'asc');
            var chooser_data = query_collection.map(function(query) {
                return query.toJSON();
            });
            deferred.resolve(chooser_data);

        }).fail(function() {
            deferred.reject();
        });

        return deferred.promise();
    },

    get_comments: function() {
        return navigatorApp.comments.store.get_by_project(this);
    },

});

Backbone.Relational.store.addModelScope({QueryModel: QueryModel, ProjectModel: ProjectModel});


const ProjectCollection = Backbone.Collection.extend({
    sync: Backbone.localforage.sync('Project'),
    find: Backbone.localforage.find,
    model: ProjectModel,

    // initialize model
    initialize: function() {
        console.log('ProjectCollection.initialize');
    },

    // TODO: refactor this to a generic base class
    sortByField: function(fieldName, direction) {
        var _this = this;
        var _comparator_ascending = function(a, b) {
            a = a.get(_this.sort_key);
            b = b.get(_this.sort_key);
            return a > b ?  1
                 : a < b ? -1
                 :          0;
        };
        var _comparator_descending = function(a, b) { return _comparator_ascending(b, a); }
        this.comparator = _comparator_ascending;
        if (_.str.startsWith(direction, 'd')) {
            this.comparator = _comparator_descending;
        }
        this.sort_key = fieldName;
        this.sort();
        return this;
    },

    // get project object from storage or create new one
    // TODO: maybe make it more generic, esp. the uniqueness checking
    get_or_create: function(name, options) {

        var _this = this;

        var records = this.where({name: name});
        log('ProjectCollection.get_or_create records:', records);

        // FIXME: should raise an exception in this case, right?
        if (!records) return;

        var project = records[0];


        // deferred which will get signalled when we're done with everything object storage
        var deferred = $.Deferred();
        var succeed = function() {
            if (options && options.success) {
                options.success(project);
            }
            deferred.resolve(project);
        };

        // load existing project
        if (project) {
            console.log('ProjectModel.load');

            // refetch project to work around localforage.backbone vs. backbone-relational woes
            // otherwise, data storage mayhem may happen, because of model.id vs. model.sync.localforageKey mismatch
            project.fetch({success: function() {
                $.when(project.fetchRelated('basket')).then(succeed);
            }});

        // create new project
        } else {
            console.log('ProjectModel.create');

            // create basket for new project
            const { BasketModel } = require("patzilla.navigator.components.basket/basket");
            var basket = new BasketModel();

            // save basket
            basket.save(null, {success: function() {

                // create new project instance
                project = new ProjectModel({ name: name, created: now_iso(), basket: basket });

                // create project in collection
                _this.create(project, {success: function() {

                    // workaround: this makes deleting a freshly created project work
                    _this.add(project);

                    // fetch associated basket objects
                    $.when(project.fetchRelated('basket')).then(function() {

                        // update backreference to project object on basket object
                        var basket = project.get('basket');
                        basket.save({'project': project}, {success: function() {

                            // refetch project again and finally end this damn chain
                            project.fetch({success: function() {
                                $.when(project.fetchRelated('basket')).then(succeed);

                            }, error: function(project) {
                                console.error('Could not fetch project: ' + JSON.stringify(project));
                                deferred.reject(project);
                            }});

                        }});
                    });

                }});

            }});

        }

        return deferred;

    },

});


// Renders the organization/project breadcrumb and project switcher.
export const ProjectChooserView = View.extend({

    template: require('./project.html'),

    templateContext: function() {
        // Expose the localforage namespace as the organization label.
        return {
            organization: navigatorApp.options.config.get('context'),
        };
    },

    initialize: function() {
        console.log('ProjectChooserView.initialize');

        this.data_list_selector = '#project-chooser-list ul';

        // TODO: Optimize this!
        this.listenTo(this.model, "change", this.render);
        this.listenTo(this, "render", this.setup_ui);
    },

    render_attempt: function(item) {
        // Suppress rendering if model is present but nothing actually changed
        if (item && item.changed && _.isEmpty(item.changed)) {
            log('ProjectChooserView: Skip rendering');
            return;
        }
        return View.prototype.render.call(this);
    },

    onDomRefresh: function() {
        console.log('ProjectChooserView.onDomRefresh');
    },

    projectname_validate: function(projectname) {
        return project_name_validation_error(this.collection, projectname);
    },

    setup_ui: function() {
        console.log('ProjectChooserView.setup_ui');

        var _this = this;

        // Wire project renaming and populate the project switcher.
        var $project_chooser = $('#project-chooser-name');

        // 1. rename a project by making the project name inline-editable
        $project_chooser.editable({
            mode: 'inline',
            placeholder: 'Enter project name',
            success: function(response, projectname) {
                // rename project
                _this.model.set('name', projectname);
                _this.model.save();
            },
            validate: function(value) {
                return _this.projectname_validate(value);
            },
        });

        // 2. set project name
        this.set_name(this.model.get('name'));


        // 3. populate dropdown-menu for switching the current project

        // where to append the project entries
        var container = $(this.data_list_selector);
        var collection = this.collection;

        // sort collection by modification date, descending
        // TODO: refactor to ProjectChooserItemView, introduce ProjectChooserModel
        container.empty();
        collection.sortByField('modified', 'desc').each(function(project) {
            var name = project.get('name');
            var modified = project.get('modified');
            // TODO: refactor to project.html
            var entry = _.template(
                '<li>' +
                    '<a class="dropdown-item incognito d-flex justify-content-between" href="javascript: void(0);" data-value="<%= name %>">' +
                        '<span class=""><%= name %></span>' +
                        '<span class="ms-5"><%= modified %></span>' +
                    '</a>' +
                '</li>')({name: name, modified: moment(modified).fromNow()});
            container.append(entry);
        });

        // make project entry links switch to the selected project
        var project_links = container.find('a');
        project_links.off('click');
        project_links.on('click', function() {
            var projectname = $(this).data('value').toString();
            console.info('Switching to project:', projectname);
            navigatorApp.trigger('project:load', projectname);
        });

    },

    start_create_project: function() {

        var _this = this;

        // Switch the name editor from renaming to project creation.
        var chooser = $('#project-chooser-name');
        chooser.off();
        chooser.editable('destroy');
        chooser.editable({
            mode: 'inline',
            toggle: 'manual',
            placeholder: 'Enter new project name',
            success: function(response, projectname) {
                navigatorApp.trigger('project:load', projectname);
                navigatorApp.ui.notify(
                    'Project "' + projectname + '" created.',
                    {type: 'success', icon: 'glyphicon-plus'});
            },
            validate: function(value) {
                return _this.projectname_validate(value);
            },
        });

        chooser.editable('show');
        chooser.editable('setValue', '');

        chooser.on('hidden', function(event, reason) {
            if (reason != 'save') {
                chooser.editable('destroy');
                _this.setup_ui();
            }
        });

    },

    set_name: function(name) {
        // set project name
        if (name) {
            $('#project-chooser-name').editable('setValue', name);
        } else {
            $('#project-chooser-name').hide();
        }
    },

    clear: function() {
        this.set_name();
        $(this.data_list_selector).empty();
    },

});

navigatorApp.on("before:start", function(options) {

    var _this = this;

    // data storage / project bootstrapper
    // 1. load data from ProjectCollection
    // 2. compute project name to be initialized, from "project=" url query parameter; otherwise use <today>, e.g. "2014-05-22"
    // 3. get project object; otherwise create a new one
    // 4. emit "project:ready" event

    // load project when receiving "project:load" event
    this.listenTo(this, 'project:load', function(projectname) {

        log('project:load happened for:', projectname);

        // remember current project name to detect project-switch later
        var projectname_before;
        if (this.project) {
            projectname_before = this.project.get('name');
        }

        var _this = this;
        $.when(this.projects.get_or_create(projectname)).done(function(project) {

            _this.trigger('project:ready', project);

            // if project names differ, emit changed event
            if (projectname != projectname_before) {
                _this.trigger('project:changed', project);
            }

        }).fail(function(project) {
            _this.trigger('project:ready');

        });

    });

    // fetch all projects and activate designated one
    this.listenTo(this, 'projects:initialize', function(projectname) {

        log('projects:initialize received');

        var _this = this;

        // use project name from config (propagated from current url)
        if (!projectname) {
            projectname = this.options.config.get('project');
        }
        // use default project name
        /*
        if (!projectname) {
            projectname = 'ad-hoc;
        }
        */

        this.listenTo(navigatorApp, 'localforage:ready', function() {
            log('localforage:ready-project');
            _this.projects = new ProjectCollection();
            _this.projects.fetch({
                success: function(response) {
                    // load designated project
                    _this.trigger('project:load', projectname);
                },
                error: function(response) {
                    console.log('fetch-error');
                    // load designated project
                    //_this.trigger('project:load', projectname);
                },
            });
        });

    });

    // Fetch all projects on application start and initialize designated or default project.
    // HACK: Skip initialization if another load operation (e.g. by database-transfer) is already
    //       in progress. database-transfer will trigger projects:initialize after import happened.
    // TODO: project and comment loading vs. application bootstrapping are not synchronized yet
    if (!this.LOAD_IN_PROGRESS) {
        this.trigger('projects:initialize');
    }

    /*
    TODO

    // Instancing the collection and the view
    var collectionInstance = new MyCollection();
    var myFormView = new MyFormView({
        el: $('<div>', {'class': 'content'}).appendTo(document.body),
        collection: collectionInstance
    });

    myFormView.render();
    collectionInstance.fetch();
    */

});
