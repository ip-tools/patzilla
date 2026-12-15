// -*- coding: utf-8 -*-
// (c) 2014-2026 Andreas Motl <andreas.motl@ip-tools.org>
'use strict';

/**
 * --------------------
 * Bootstrap foundation
 * --------------------
 */

console.info('Load foundation');

// Application core
console.info('Load application');
require('patzilla.navigator.app.main');
require('patzilla.navigator.workspace.project');
require('patzilla.navigator.workspace.organization');
require('patzilla.navigator.workspace.manager');
require('patzilla.navigator.app.ui');
require('patzilla.navigator.app.document');

// Application components
console.info('Load application components');

// Semi-essential application components
// TODO: Currently, quite some core machinery relies on the querybuilder. Improve that!
require('patzilla.navigator.components.querybuilder');

// Keywords, comments and rating
require('patzilla.navigator.components.storage');
require('patzilla.navigator.components.project');
require('patzilla.navigator.workspace.project.settings');
require('patzilla.navigator.components.keywords');
require('patzilla.navigator.components.basket');
require('patzilla.navigator.components.comment');

// Optional application components
require('patzilla.navigator.components.analytics');
require('patzilla.navigator.components.crawler');
require('patzilla.navigator.components.export');
require('patzilla.navigator.components.hotkeys');
require('patzilla.navigator.components.permalink');
require('patzilla.navigator.components.reading');
require('patzilla.navigator.components.viewport');
require('patzilla.navigator.components.waypoints');
require('patzilla.navigator.components.stack');

// Bootstrap the application after registering all components
navigatorApp.on("before:start", function(options) {
    this.listenToOnce(this, 'application:init', function() {
        this.showView(this.mainView);
        this.trigger('application:boot');
    });
});
