// -*- coding: utf-8 -*-
// (c) 2014-2026 Andreas Motl <andreas.motl@ip-tools.org>
'use strict';

import {CollectionView} from 'marionette';
const {dispose_bootstrap_components} = require("patzilla.lib.util");
const {OpsExchangeDocumentView} = require("patzilla.navigator.app.document/document-view");

export const OpsExchangeDocumentCollectionView = CollectionView.extend({
    tagName: "div",
    id: "ops-collection-container",
    className: "",
    template: require('./results-list.html'),
    childView: OpsExchangeDocumentView,
    childViewEventPrefix: 'childview',

    initialize: function(options) {
        console.log('OpsExchangeDocumentCollectionView.initialize');
    },

    // Override and disable add:render event, see also:
    // https://github.com/marionettejs/Marionette/issues/640
    _initialEvents: function() {
        if (this.collection && !this._isRendered) {
            //this.listenTo(this.collection, "add", this.addChildView, this);
            this.listenTo(this.collection, "remove", this._onCollectionRemove, this);
            this.listenTo(this.collection, "reset", this.render, this);
        }
    },

    // Override the "close" method, otherwise the events bound by "_initialEvents" would vanish
    // which leads to the view children not being re-rendered when resetting its collection.
    // See also region.show(view, {preventClose: true}) in more recent versions of Marionette.
    close: function() {
    },

    onBeforeRender: function() {
        dispose_bootstrap_components(this.el);
    },

    onRender: function() {
        console.log('OpsExchangeDocumentCollectionView.onRender');
    },

    onDomRefresh: function() {
        console.log('OpsExchangeDocumentCollectionView.onDomRefresh');
    },

});
