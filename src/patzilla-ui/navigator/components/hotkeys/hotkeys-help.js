// -*- coding: utf-8 -*-
// (c) 2014-2026 Andreas Motl <andreas.motl@ip-tools.org>
'use strict';

import {View} from 'marionette';

require('jquery.shorten.1.0');
require('./hotkeys-help.css');

import {renderShortcuts} from './shortcuts';

// Override key event listeners as no-ops, because they are not needed on the help page.
var elbody = document.getElementsByTagName('body')[0];
elbody.addEventListener("keydown", function(event) {
    event.stopImmediatePropagation();
}, true);
elbody.addEventListener("keyup", function(event) {
    event.stopImmediatePropagation();
}, true);

export const HotkeysHelpView = View.extend({

    template: require('./hotkeys-help.html'),

    initialize: function() {
        console.log('HelpHotkeysView.initialize');
    },

    onDomRefresh: function() {
        console.log('HelpHotkeysView.onDomRefresh');
        renderShortcuts(this.el);
        $(".expandable").shorten({showChars: 0, moreText: 'more', lessText: 'less'});
    },

});
