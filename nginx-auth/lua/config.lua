-- -*- coding: utf-8 -*-
-- (c) 2014 Andreas Motl, Elmyra UG <andreas.motl@elmyra.de>

config = {

    auth = {

        -- Login form vs. HTTP Basic authentication is configured in the application's
        -- `[auth] basic_auth_enabled` setting, because the application owns `/auth`.

        -- Host names whose visitors do not need to sign in, e.g. public "patentview" domains.
        -- Names must match exactly, lowercase and without port. Admin resources stay protected.
        -- The client chooses the `Host` header, so everyone who can reach this server
        -- can use this exception by naming one of these hosts.
        anonymous_hosts = {
            --'patentview.ip-tools.io',
        },

        -- name of the native session cookie, keep aligned with `session_cookie_name` in the `[auth]` section of the application configuration
        session_cookie_name = 'patzilla_session',

    },

};

return config;
