// -*- coding: utf-8 -*-
// (c) 2014-2026 Andreas Motl <andreas.motl@ip-tools.org>
'use strict';

/**
 * Selection state for Bootstrap 5 button groups.
 *
 * The native `input.btn-check` elements own the selection. This model only
 * derives application state from them, and updates summary labels or
 * drill-down sections.
 */
export const SelectionState = Backbone.Model.extend({

    initialize: function() {
        log('SelectionState.initialize');
    },

    get_state: function(elements) {
        elements = elements || this.get('elements');
        var modifiers = {};
        _.each(elements, function(element) {
            var $el = $(element);
            var name = $el.data('name');
            if (!name) return;

            var state = $el.prop('checked');
            var modifier = $el.data('modifier') || $el.data('value');

            if (modifier) {
                var defaults = {};
                defaults[name] = {};
                _.defaults(modifiers, defaults);
                modifiers[name][modifier] = state;
            } else {
                modifiers[name] = state;
            }
        });
        return modifiers;
    },

    reset: function(elements) {
        _.each(elements, function(element) {
            $(element).prop('checked', element.defaultChecked);
        });
    },

    update_selection: function() {

        // Not each widget wants to display its selection.
        if (!this.get('container')) return;

        var _this = this;
        var state = this.get_state();

        var containers = this.get('container').find('.btn-group');

        _.each(containers, function(container, index) {

            var name = $(container).data('name');
            var data = _this.findKeysOfTruthyValues(state[name]);
            var labels = _this.get_selection_labels(container, name, data);
            var label_target = $(container).data('label-target');
            $(label_target).text(labels.join(', '));

        });

    },

    get_selection_labels: function(container, name, entries) {
        var labels = [];
        for (var i in entries) {
            var entry = entries[i];
            var element = $(container).find('[data-name="' + name + '"][data-value="' + entry + '"]');
            var label = element.data('label');
            labels.push(label);
        }
        return labels;
    },

    findKeysOfTruthyValues: function(obj) {
        var keys = [];
        for (var key in obj) {
            var value = obj[key];
            if (value) {
                keys.push(key);
            }
        }
        return keys;
    },

    handle_drilldown: function(elements) {

        elements = elements || this.get('elements');

        // Compute button state
        var state = this.get_state(elements);

        // Iterate all elements and appropriately toggle visibility
        // for elements linked via "data-drill-down" attributes.
        _.each(elements, function(element, index) {
            var $el = $(element);

            // Get state of single element
            var name = $el.data('name');
            var value = $el.data('value');
            var element_state = state[name][value];

            // Get linked element
            var linked_element = $($el.data('drill-down'));

            // Toggle visibility
            if (linked_element) {
                if (element_state) {
                    linked_element.show();
                } else {
                    linked_element.hide();
                }
            }
        });

    },

});
