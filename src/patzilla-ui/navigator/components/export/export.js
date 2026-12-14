// -*- coding: utf-8 -*-
// (c) 2016-2018 Andreas Motl <andreas.motl@ip-tools.org>
'use strict';

import moment from "moment";

require('jquery.redirect');
require('bootstrap-slider/dist/css/bootstrap-slider');
const Slider = require('bootstrap-slider');
import {SelectionState} from "patzilla.lib.selection";

export const ExportPlugin = Backbone.Model.extend({

    initialize: function() {

        console.log('Initialize ExportPlugin');

        this.dialog = $();
        this.widgets_ready = false;
        this.share_link_request = 0;
        this.share_link_context = undefined;
        this.prepared_project_id = undefined;

        // The workspace layout is available after the application has booted.
        this.listenTo(navigatorApp, 'application:boot', this.setup_panel);

        // Invalidate export while a replacement project is loading.
        this.listenTo(navigatorApp, 'project:load', this.on_project_load);

        // Keep an open export panel in sync with project switches.
        this.listenTo(navigatorApp, 'basket:activated', this.on_basket_activated);

    },

    on_project_load: function() {
        this.prepared_project_id = undefined;
        this.share_link_context = undefined;
        if (!navigatorApp.projectWorkspace || navigatorApp.projectWorkspace.active_tab !== 'export') {
            return;
        }
        this.set_controls_disabled(true);
    },

    set_controls_disabled: function(disabled) {
        // Guard actions whose target project is still being loaded.
        this.dialog.find(
            '#export-dialog-send-button, #share-link-numberlist-copy, #share-link-numberlist-open, ' +
            '#share-link-external-copy, #share-link-external-open'
        ).prop('disabled', disabled);
    },

    on_basket_activated: function() {
        if (!navigatorApp.projectWorkspace || navigatorApp.projectWorkspace.active_tab !== 'export') {
            return;
        }

        // Empty collections cannot produce export links; return to search.
        if (!navigatorApp.basketModel || navigatorApp.basketModel.empty()) {
            this.set_controls_disabled(false);
            navigatorApp.projectWorkspace.activate('search');
            navigatorApp.ui.notify(
                'The selected project has an empty collection.',
                {type: 'info', icon: 'glyphicon-info-sign'});
            return;
        }

        this.prepare_panel();
    },

    setup_panel: function() {

        // Load panel html from template and mount it into the workspace.
        if (this.dialog.length) {
            return true;
        }

        var container = $('#export-region');
        if (!container.length) {
            console.warn('Export panel container not available.');
            return false;
        }

        this.dialog = $(require('./export.html')({}));
        this.dialog.appendTo(container);
        return true;

    },

    setup_widgets: function() {

        // Slider and selection widgets require a visible panel.
        if (this.widgets_ready || !this.dialog.length) {
            return;
        }

        var dialog = this.dialog;

        // Define expiration time steps.
        var expiration_steps = ["short", "medium", "long"];

        // Extend share time when having special permissions.
        if (navigatorApp.options.theme.get('ui.sharing.extra_long')) {
            expiration_steps.push("extra-long");
        }

        // Initialize expiration time slider.
        this.ttl_element = dialog.find('#expiration-time-slider');
        this.ttl_slider = new Slider('#expiration-time-slider', {
            ticks: _.range(1, expiration_steps.length + 1),
            ticks_labels: expiration_steps,
            min: 1,
            max: expiration_steps.length,
            step: 1,
            value: 1,
            tooltip: 'hide',
        });

        // Track the native Bootstrap button-group selection.
        this.selection = new SelectionState({
            container: dialog,
            elements: dialog.find('.export-format,.export-content'),
        });
        this.setup_dialog();

        this.widgets_ready = true;

    },

    setup_dialog: function() {

        var _this = this;
        var dialog = this.dialog;

        // Setup tooltips
        dialog.find('.has-tooltip').each(function() {
            bootstrap.Tooltip.getOrCreateInstance(this);
        });

        // Update selection texts and subcomponents when the native
        // Bootstrap button-group selection changes.
        dialog.off('change.export').on('change.export', 'input.btn-check', function(event) {

            // Display tooltip text in footer
            _this.propagate_action_text($(this));
            _this.update_status("");

            // Update summary labels and drill-down sections
            _this.selection.update_selection();
            _this.selection.handle_drilldown();

            // An element on the "Link" screen needs an update when actually displayed.
            _this.update_expiration_time();

        });

    },

    setup_screens: function(options) {

        var _this = this;
        var dialog = this.dialog;

        // Why is this happening to me?
        // TODO: Refactor to server-based storage and upgrade to latest Backbone, Marionette and auxiliaries.

        // When taking the basket model from the project - where there should be a valid
        // reference, actually - it will be "null" after creating a new project. BÄM.
        //var basket = navigatorApp.project.get('basket');

        // At least, there seems to be a valid reference here, so let's use that one.
        var basket = navigatorApp.basketModel;

        // ------------------------------------------
        // "Zip Archive" screen
        // ------------------------------------------

        // Behaviour for "All" buttons
        dialog.find('[data-select-all]').off('click').on('click', function(event) {

            event.preventDefault();

            // Toggle all checkboxes in the surrounding button group.
            var targets = $(this).closest('.btn-group').find('input.export-content');
            var select = targets.filter(':not(:checked)').length > 0;
            targets.prop('checked', select);

            // Update selection text and drill-down sections
            _this.selection.update_selection();
            _this.selection.handle_drilldown();
        });

        // ------------------------------------------
        // "Display" screen
        // ------------------------------------------

        var numbers_rated = basket.get_numbers({seen: false});
        var numbers_seen = basket.get_numbers({seen: true});
        dialog.find('#result-count-rated').html('#' + numbers_rated.length);
        dialog.find('#result-count-seen').html('#' + numbers_seen.length);
        dialog.find('#result-content-rated').val(numbers_rated.join('\n'));
        dialog.find('#result-content-seen').val(numbers_seen.join('\n'));

        // "Copy to clipboard" buttons
        var notification_wrapper = dialog[0];
        navigatorApp.ui.copy_to_clipboard_bind_button('text/plain', function () {
            return dialog.find('#result-content-rated').val();
        }, {element: dialog.find('#result-content-rated-copy'), wrapper: notification_wrapper});
        navigatorApp.ui.copy_to_clipboard_bind_button('text/plain', function () {
            return dialog.find('#result-content-seen').val();
        }, {element: dialog.find('#result-content-seen-copy'), wrapper: notification_wrapper});

        // ------------------------------------------
        // "Link" screen
        // ------------------------------------------

        // Setup content: System url
        var url = basket.get_numberlist_url();
        if (url) {
            dialog.find('#share-link-numberlist').val(url);
        } else {
            console.error('Project collection is empty or link generation failed.');
        }

        // Update expiration time
        _this.update_expiration_time();

        // TTL widget
        // Setup content: Public/anonymous url
        //var ttl_element = dialog.find('#expiration-time-slider');
        _this.ttl_element.off('change').on('change', function(slideEvt) {
            //var oldValue = slideEvt.value.oldValue;
            //var newValue = slideEvt.value.newValue;
            //var value = $(this).data('slider').getValue();
            //log('value:', value);

            // Update expiration time stuff after widget was acted on
            _this.update_expiration_time();
        });

        // "Copy to clipboard" buttons
        var notification_wrapper = dialog[0];
        navigatorApp.ui.copy_to_clipboard_bind_button('text/plain', function() {
            return dialog.find('#share-link-numberlist').val();
        }, {element: dialog.find('#share-link-numberlist-copy'), wrapper: notification_wrapper});
        navigatorApp.ui.copy_to_clipboard_bind_button('text/plain', function() {
            return dialog.find('#share-link-external').val();
        }, {element: dialog.find('#share-link-external-copy'), wrapper: notification_wrapper});

        // Input fields: Autoselect on focus
        dialog.find('#share-link-numberlist,#share-link-external').off('focus').on('focus', function(event) {
            $(this).trigger('select');
        });

        // "Open link" buttons
        dialog.find('#share-link-numberlist-open').off('click').on('click', function() {
            var url = dialog.find('#share-link-numberlist').val();
            if (url) {
                open(url);
            }
        });
        dialog.find('#share-link-external-open').off('click').on('click', function() {
            var url = dialog.find('#share-link-external').val();
            if (url) {
                open(url);
            }
        });

        // ------------------------------------------
        // Submit button
        // ------------------------------------------
        dialog.find('#export-dialog-send-button').off('click');
        dialog.find('#export-dialog-send-button').on('click', function(event) {

            options.element_spinner = dialog.find('#export-dialog-spinner');
            options.element_status  = dialog.find('#export-dialog-status');

            options.dialog = {
                what: dialog.find('#export-dialog-what').val(),
                remark: dialog.find('#export-dialog-remark').val(),
            };
            /*
            _this.submit(options).then(function() {
                dialog.find('#export-dialog-send-button').hide();
            });
            */
            _this.submit(options);
        });
        dialog.find('#export-dialog-send-button').show();

    },

    prepare_panel: function(options) {

        options = options || {};

        // Ensure the panel exists and the application state is usable.
        if (!this.setup_panel()) {
            return false;
        }
        if (!navigatorApp.project || !navigatorApp.basketModel) {
            navigatorApp.ui.notify('Project subsystem not started.', {type: 'warning'});
            return false;
        }

        var dialog = this.dialog;

        // Setup the panel widgets after it became visible.
        this.setup_widgets();

        // Add project name to panel header.
        dialog.find('#export_title').html(navigatorApp.project.get('name'));

        // Setup panel screens.
        this.setup_screens(options);

        dialog.find('#export-dialog-status-text').empty();
        this.ttl_slider && this.ttl_slider.relayout();

        // Re-enable actions only after the panel matches the active project.
        this.prepared_project_id = navigatorApp.project.id;
        this.set_controls_disabled(false);

        return true;

    },

    propagate_action_text: function($el) {
        var action_text = $el.data('action-text');
        this.update_action(action_text);
    },

    update_action: function(text, success, failure) {
        var element = $('#export-dialog-action-text');
        this.update_footer_text(element, text, success, failure);
    },

    update_status: function(text, success, failure) {
        var element = $('#export-dialog-status-text');
        this.update_footer_text(element, text, success, failure);
    },

    update_footer_text: function(element, text, success, failure) {
        element.removeClass('text-danger').removeClass('text-success');
        if (success) {
            element.addClass('text-success');
        }
        if (failure) {
            element.addClass('text-danger');
        }
        element.html(text);
    },

    get_expiration_time: function() {
        //var slider_val = this.dialog.find('#expiration-time-slider').data('slider').getValue();
        var slider_val = this.ttl_slider.getValue();
        //log('slider_val:', slider_val);
        var now = moment();
        var kmap = {
            'd': moment().add(1, 'days'),
            '1': moment().add(7, 'days'),
            '2': moment().add(30, 'days'),
            '3': moment().add(0.5, 'years'),
            '4': moment().add(5, 'years'),
        };
        var exp = kmap[slider_val] || kmap['d'];
        //log('exp:', exp);
        return exp;
    },

    update_expiration_time: function() {

        //log('============ update_expiration_time');

        // Update content in slider widget.
        var expiration = this.get_expiration_time();
        var when = expiration.fromNow();
        this.dialog.find('#expiration-time-human').html(when);

        // Relayout slider widget.
        //this.dialog.find('#expiration-time-slider').slider('relayout');
        this.ttl_slider.relayout();

        var expiration = parseInt(this.get_expiration_time().diff(moment()) / 1000);
        //log('expiration:', expiration);

        var basket = navigatorApp.basketModel;
        var _this = this;
        var request = ++this.share_link_request;
        var context = [
            navigatorApp.project && navigatorApp.project.id,
            navigatorApp.project && navigatorApp.project.get('name'),
            basket.id,
            basket.get_numbers().join(','),
            this.ttl_slider.getValue(),
        ].join('|');

        // Keep a valid link for unchanged inputs; clear it when they change.
        if (context !== this.share_link_context) {
            this.share_link_context = context;
            this.dialog.find('#share-link-external').val('');
        }

        var promise = basket.get_numberlist_url_liveview(expiration);
        if (!promise) {
            return;
        }
        promise.then(function(url) {
            // Ignore links which arrive after a newer project refresh.
            if (request !== _this.share_link_request) {
                return;
            }
            if (url) {
                _this.dialog.find('#share-link-external').val(url);
            } else {
                console.error('Project collection is empty or link generation failed.');
            }
        }, function(error) {
            // Keep the previous link when a same-context refresh fails.
            if (request === _this.share_link_request) {
                console.error('Could not generate share link:', error);
            }
        });

    },

    submit: function(options) {

        var state = this.selection.get_state();

        var _this = this;
        var element = options.element;

        var spinner = $(options.element_spinner);
        var status_text = $(options.element_status);
        spinner.show();

        // Never submit against a project different from the displayed panel.
        if (!navigatorApp.project || navigatorApp.project.id !== this.prepared_project_id) {
            spinner.hide();
            _this.update_status('Project changed. Please reopen Export.', false, true);
            return;
        }

        if (_.any(state.format)) {
            var format = _.invert(state.format)[true];
            if (_(['csv', 'odt', 'xlsx', 'pdf', 'zip']).contains(format)) {
                if (format == 'zip' && !_.any(state.report) && !_.any(state.media)) {
                    spinner.hide();
                    _this.update_status('Please choose any report or media format.', false, true);
                    return;
                }
                $.when(_this.export_dossier(format, {report: state.report, media: state.media})).then(function() {
                    spinner.hide();
                    _this.update_status('Data export requested.', true);
                }).fail(function() {
                    spinner.hide();
                    _this.update_status('Data export failed.', false, true);
                });
            } else if (state.format.link_embed) {
                spinner.hide();
                _this.update_status('Please use the HTTP URLs displayed above.<br>' +
                    'There is no other export available on this page.', false, true);
            } else {
                spinner.hide();
                _this.update_status('Output format "' + format + '" is not available for export.', false, true);
            }
        } else {
            spinner.hide();
            _this.update_status('Please select output format.', false, true);
        }

    },

    export_dossier: function(format, options) {
        options = options || {};
        var deferred = $.Deferred();
        this.get_dossier_data().then(function(dossier) {
            dossier.options = options;
            log('dossier:', dossier);
            var url = _.template('/api/util/export/dossier.<%= format %>')({ format: format});
            $.redirect(url, { json: JSON.stringify(dossier) }, 'POST', '_blank');
            deferred.resolve();
        }).fail(function() {
            deferred.reject();
        });
        return deferred.promise();
    },

    get_dossier_data: function() {

        var deferred = $.Deferred();

        var user = navigatorApp.options.config.get('user');
        var project = navigatorApp.project;
        var basket = project.get('basket');

        var seen = basket.get_records({seen: true});
        var rated = basket.get_records({seen: false, dismiss: false});
        var dismissed = basket.get_records({seen: false, dismiss: true});

        var projectname = project.get('name');
        var comments = project.get_comments().toJSON();

        $.when(project.get_queries()).then(function(queries) {
            var dossier = {
                user: user,
                name: projectname,
                project: project.toJSON(),
                queries: queries,
                collections: {
                    rated: rated,
                    dismissed: dismissed,
                    seen: seen,
                },
                comments: comments,
            };
            deferred.resolve(dossier);
        });

        return deferred.promise();
    },

});

navigatorApp.on("before:start", function(options) {

    this.exporter = new ExportPlugin();
    this.register_component('export');

    /*
    this.listenTo(this, 'basket:activated', function(basket) {
        this.exporter.setup_ui();
    });
    */

});
