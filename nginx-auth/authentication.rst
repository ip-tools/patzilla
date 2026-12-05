Authentication flow
===================

``nginx-auth`` does not issue an authentication cookie of its own. Credential
checks and session management are owned by the application, so all sign-in
methods create the same revocable server-side session.


Signing in
----------
A browser submits the login form to ``/auth`` (``login-form`` mode), or sends
HTTP Basic credentials when ``config.auth.mode`` is ``basic-auth``. In both
cases, ``authentication.lua`` calls ``isis.authenticate_user()``, which posts
the credentials to the application's ``/api/identity/auth`` endpoint.

On success, the application creates a ``UserSession`` and responds with a
``patzilla_session`` cookie. ``nginx-auth`` forwards the application's
``Set-Cookie`` header to the browser.

The session cookie is HttpOnly, uses ``Path=/``, the configured ``SameSite``
policy, and ``Secure`` when the application sees HTTPS or when
``[auth] session_cookie_secure`` is enabled. Its name, lifetime, and renewal
threshold are configured in the application's ``[auth]`` section. The
``session_cookie_name`` setting in ``nginx-auth/lua/config.lua`` must match it.


Authenticated requests
----------------------
On every request, ``access.lua`` calls ``isis.verify_session_cookie()`` with
the browser's ``patzilla_session`` cookie. The application validates the
session against MongoDB, performs sliding renewal when necessary, and returns
the public user profile. ``nginx-auth`` then propagates ``X-User-Id``,
``X-User-Username``, ``X-User-Fullname``, ``X-User-Tags``, and
``X-User-Modules`` to the upstream application.

A renewed session cookie is forwarded to the browser in the same way. Revoked,
expired, malformed, or unknown sessions are treated as anonymous requests.


Signing out
-----------
``/logout`` is handled by the application, which revokes the server-side
session and expires the ``patzilla_session`` cookie.


Configuration
-------------
``nginx-auth/lua/config.lua`` only needs ``session_cookie_name``, which must
match the application's ``[auth] session_cookie_name``. The application owns
the session lifetime and renewal policy.
