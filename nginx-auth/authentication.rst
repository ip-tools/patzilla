Authentication flow
===================

``nginx-auth`` is an access gate in front of the application. It does not
check credentials, issue authentication cookies, or manage sessions. The
application owns all of that in its ``patzilla.auth`` package, so password
sign-in, HTTP Basic authentication, and magic links share the same revocable
server-side session.


Signing in
----------
All sign-in requests are handled by the application:

- The login form posts to ``/auth`` (``[auth] basic_auth_enabled = false``).
- With ``basic_auth_enabled = true``, ``/auth`` returns an HTTP Basic challenge
  instead. Credentials are verified by the application, not by Lua.
- Magic links are requested and verified through the application as well.

On success, the application creates a ``UserSession`` and responds with a
``patzilla_session`` cookie. The cookie is HttpOnly, uses ``Path=/``, the
configured ``SameSite`` policy, and ``Secure`` when the application sees HTTPS
or when ``[auth] session_cookie_secure`` is enabled. Its name, lifetime, and
renewal threshold are configured in the application's ``[auth]`` section. The
``session_cookie_name`` setting in ``nginx-auth/lua/config.lua`` must match it.


Authenticated requests
----------------------
On every protected request, ``access.lua`` applies the path, host, and admin
rules. It then calls ``isis.verify_session_cookie()``, which asks the
application's ``/api/identity/session`` endpoint to validate the browser's
``patzilla_session`` cookie exactly once.

The application validates the session against MongoDB, performs sliding
renewal when necessary, and returns the public user profile. ``nginx-auth``
forwards a renewed or cleared ``Set-Cookie`` header to the browser and passes
only ``X-User-Id`` to the upstream application.

The application trusts ``X-User-Id`` only when the transport peer is listed in
``[auth] trusted_proxies``. It then loads the user by id and does not validate
the session cookie a second time. Configure this with the address nginx uses to
reach the application, usually ``127.0.0.1``. In container deployments, use the
container-network address or a shared-secret setup, and make sure every proxy
location overwrites ``X-User-Id``.


Signing out
-----------
``/logout`` is handled by the application, which revokes the server-side
session and expires the ``patzilla_session`` cookie.


Configuration
-------------
``nginx-auth/lua/config.lua`` only contains the session cookie name and the
anonymous host list. Authentication mode, session lifetime, renewal policy,
and proxy trust are configured in the application's ``[auth]`` section.
