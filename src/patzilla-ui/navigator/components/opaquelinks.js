// -*- coding: utf-8 -*-
// (c) 2014-2016 Andreas Motl, Elmyra UG
'use strict';

// generate opaque token from parameter object
function opaquetoken(params, options) {
    var deferred = $.Deferred();
    var url = '/api/opaquelinks/token';
    if (options && options.ttl) {
        url += '?ttl=' + options.ttl;
    }
    $.ajax({
        method: 'post',
        url: url,
        data: JSON.stringify(params),
        contentType: "application/json; charset=utf-8",
    }).then(function(payload) {
        if (payload) {
            deferred.resolve(payload);
        }
    }).catch(function(error) {
        console.warn('Error while signing opaque parameters', error);
        deferred.reject(error);
    });
    return deferred.promise();
}

// generate url with opaque token from parameter object
function opaquetoken_query(params, options) {
    var deferred = $.Deferred();
    opaquetoken(params, options).then(function(token) {
        var query_part = 'op=' + token;
        deferred.resolve(query_part);
    });
    return deferred.promise();
}

export function opaque_param(params, options) {

    // serialize state into opaque parameter token
    // TODO: make this idempotent by saving the original "href" contents into a "data" attribute
    // if we can reperform the token generation on each click, liveview documents will live forever
    // i.e. can always spawn liveview links with valid tokens; OTOH, think about the implications first

    params = params || {};

    // skip if "op" is already in url
    /*
    if (params['op']) {
        return $.Deferred().resolve('op=' + params['op']);
    }
    */

    // Delete "op" parameter from URL
    delete params['op'];

    // sign parameters, generate JWT token and opaque parameter url
    return opaquetoken_query(params, options);

}

export function propagate_opaque_errors() {

    // TODO: Decouple from "navigatorApp" instance

    var status = navigatorApp.options.config.get('opaque.meta.status');
    if (status == 'error') {
        var errors = navigatorApp.options.config.get('opaque.meta.errors');
        _.each(errors, function(error) {

            if (error.location == 'JSON Web Token' && error.description == 'expired') {

                // Only offer a contact address when the deployment configures one.
                var tpl = _.template(
                    'We are sorry, it looks like the validity time of this link has expired at <%= expiration_date %>.' +
                    '<% if (purchase_email) { %>' +
                    '<br/><br/>' +
                    'Please contact us at <a href="mailto:<%= purchase_email %>"><%= purchase_email %></a> for getting an account.' +
                    '<% } %>');

                error.description = tpl({
                    expiration_date: error.jwt_expiry_iso,
                    purchase_email: navigatorApp.options.theme.get('ui.email.purchase')});
            }

            if (error.location == 'JSON Web Signature') {
                error.description = 'It looks like the token used to encode this request is invalid.' + ' (' + error.description + ')'
            }

            // TODO: Streamline error forwarding
            var response = {
                'status': 'error',
                'errors': [error]
            }
            navigatorApp.ui.propagate_cornice_errors(response);

        });
    }
}
