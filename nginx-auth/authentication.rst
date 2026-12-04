Authentication flow
===================

``nginx-auth`` no longer issues an authentication cookie of its own. Credential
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
``Set-Cookie`` headers to the browser, including the header that expires the
former ``Auth`` cookie.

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

The former nginx-auth ``Auth`` cookie, an HMAC-signed stateless token, is no
longer issued or accepted. It is only expired during sign-in and sign-out so
existing browsers drop it. After upgrading, users with only an ``Auth`` cookie
are asked to sign in once and then receive a ``patzilla_session`` cookie.


Signing out
-----------
``/logout`` is handled by the application, which revokes the server-side
session and expires both the ``patzilla_session`` and legacy ``Auth`` cookies.
``nginx-auth`` additionally expires the legacy ``Auth`` cookie on logout.


Configuration
-------------
The HMAC secret and the former cookie lifetime settings were removed from
``nginx-auth/lua/config.lua``. Only ``legacy_cookie_name`` (for cleanup of the
old cookie) and ``session_cookie_name`` (to match the application's cookie)
remain relevant. The application owns the session lifetime and renewal policy.
