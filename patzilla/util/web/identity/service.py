# -*- coding: utf-8 -*-
# (c) 2014-2026 Andreas Motl, Elmyra UG
import logging
from cornice.service import Service
from patzilla.util.web.identity.config import AuthSettings
from patzilla.util.web.identity.magic_link import (
    InvalidEmailError,
    MagicLinkDisabledError,
    MagicLinkError,
    RateLimitExceededError,
    get_client_ip,
    record_login,
    request_magic_link,
    resolve_base_url,
    to_local_path,
)
from patzilla.util.web.identity.session import (
    authenticate_session,
    clear_session_cookie,
    create_session,
    response_sets_session_cookie,
    revoke_session,
    set_session_cookie,
)
from patzilla.util.web.identity.store import User, UserHistory

log = logging.getLogger(__name__)


def includeme(config):
    config.add_subscriber(attach_user, "pyramid.events.ContextFound")


# ------------------------------------------
#   user injection
# ------------------------------------------
SESSION_INTROSPECTION_PATH = "/api/identity/session"


def _proxy_user(request, auth_settings):
    """
    Resolve the identity asserted by a trusted reverse proxy.

    `nginx-auth` validates the session cookie once by calling
    `/api/identity/session`, then forwards the user id with the proxied request.
    The application must not validate the same cookie a second time, so a
    trusted `X-User-Id` header takes precedence over the session cookie.

    Returns `(user, authoritative)`. `authoritative` is True when the request
    came from a configured trusted proxy and carried an `X-User-Id` header.
    A missing or inactive user then yields an anonymous placeholder.
    """
    if getattr(request, "path", "").rstrip("/") == SESSION_INTROSPECTION_PATH:
        # The introspection endpoint always validates the cookie itself. Otherwise
        # a forged header could make it report an authenticated user.
        return None, False

    userid = request.headers.get("X-User-Id")
    if not userid:
        return None, False

    # Only trust the header from a configured proxy. `nginx-auth` overwrites it
    # on every proxied request, so clients cannot inject their own user id.
    if getattr(request, "remote_addr", None) not in auth_settings.trusted_proxies:
        return None, False

    user = User.objects(userid=userid).first()  # ty: ignore[unresolved-attribute]
    if user is None or not user.is_active:
        return User(), True
    return user, True


def attach_user(event):
    """
    Attach `request.user` and `request.auth_session` to incoming requests.

    Resolution order:
    1. Reverse-proxy `X-User-Id` header from a configured trusted proxy
       (`nginx-auth`), which has already validated the session once.
    2. Native Pyramid HttpOnly session cookie (`patzilla_session`), validated
       against MongoDB `UserSession` with automatic sliding renewal.
    3. Anonymous placeholder `User()`.
    """
    request = event.request
    request.auth_session = None

    auth_settings = AuthSettings.from_registry(request.registry)

    proxy_user, proxy_authoritative = _proxy_user(request, auth_settings)
    if proxy_authoritative:
        # The edge already performed the single session lookup and forwarded the
        # resulting identity. No cookie validation here.
        request.user = proxy_user
        return

    raw_session_token = request.cookies.get(auth_settings.session_cookie_name)

    if raw_session_token:
        transient_error = False
        try:
            user, session, renewed = authenticate_session(raw_session_token, auth_settings)
        except Exception:
            # Operational error (e.g. database unavailable): the session may still be valid.
            log.exception("Failed to authenticate session cookie")
            user, session, renewed = None, None, False
            transient_error = True

        if user is not None and session is not None:
            request.user = user
            request.auth_session = session
            if renewed:
                def _renew_cookie(req, response):
                    # Do not overwrite a session cookie that the view has set already, e.g. on login.
                    if response_sets_session_cookie(response, auth_settings):
                        return
                    set_session_cookie(response, raw_session_token, auth_settings, request=req)

                request.add_response_callback(_renew_cookie)
            return

        # Clear invalid / expired / revoked session cookie. Keep it on operational errors.
        if not transient_error:
            def _clear_cookie(req, response):
                # Do not clear a session cookie that the view has set already, e.g. on login.
                if response_sets_session_cookie(response, auth_settings):
                    return
                clear_session_cookie(response, auth_settings, request=req)

            request.add_response_callback(_clear_cookie)

    request.user = User()


# ------------------------------------------
#   services
# ------------------------------------------
identity_auth = Service(
    name='identity-auth',
    path='/api/identity/auth',
    description='Identity service: perform authentication')

identity_pwhash = Service(
    name='identity-pwhash',
    path='/api/identity/pwhash/{password}',
    description='Identity service: hash password')

identity_magic_link = Service(
    name='identity-magic-link',
    path='/api/identity/magic-link',
    description='Identity service: request an email magic-link for passwordless authentication')

identity_session = Service(
    name='identity-session',
    path='/api/identity/session',
    description='Identity service: inspect current authentication session')

identity_logout = Service(
    name='identity-logout',
    path='/api/identity/logout',
    description='Identity service: revoke current authentication session')

# TODO: set user password
"""
identity_user_password = Service(
    name='identity-user-password',
    path='/api/identity/user/{username}/{password}',
    description='Identity service: set user password')
"""


# ------------------------------------------
#   password authentication
# ------------------------------------------
def authenticate_password(username, password):
    """
    Validate username/password credentials.

    Returns `(user, reason)` where reason is `ok`, `login-failed`, or
    `login-disabled`. Used by the JSON API, the login form, and HTTP Basic
    authentication, so every password login follows the same rules.
    """
    # mitigate timing attacks
    # see also:
    # http://codahale.com/a-lesson-in-timing-attacks/
    # http://emerose.com/timing-attacks-explained
    # http://carlos.bueno.org/2011/10/timing.html
    # https://code.djangoproject.com/ticket/20760
    User.crypt500(password if isinstance(password, str) else "")

    if not isinstance(username, str) or not isinstance(password, str):
        return None, "login-failed"

    username = username.strip().lower()
    if not username or not password:
        return None, "login-failed"

    # find user
    user = User.objects(username__iexact=username).first()  # ty: ignore[unresolved-attribute]
    if user is None or not user.check_password(password):
        return None, "login-failed"

    if not user.is_active:
        return None, "login-disabled"

    return user, "ok"


# ------------------------------------------
#   handlers
# ------------------------------------------
@identity_auth.decorator("post", accept="application/json", content_type="application/json")
def identity_auth_handler(request):
    """
    Authenticate a user with username and password and create a server-side session.

    The response carries the `patzilla_session` cookie. Kept for API clients;
    the browser login form and HTTP Basic authentication use `/auth`.
    """

    # Cornice also matches requests without a Content-Type header. Reject those
    # explicitly, so a cross-site request cannot smuggle a JSON body past the
    # media-type allow-list above.
    if request.content_type != "application/json":
        request.errors.status = 415
        request.errors.add('header', 'Content-Type', 'Content-Type header must be application/json')
        return

    try:
        payload = request.json
        username = payload['username'].lower()
        password = payload['password']
        assert len(username) > 0
        assert len(password) > 0
    except (KeyError, AttributeError, AssertionError, ValueError):
        request.errors.add('identity subsystem', 'authentication-failed', 'Incomplete credentials')
        return

    user, _ = authenticate_password(username, password)
    if user is not None:
        auth_settings = AuthSettings.from_registry(request.registry)
        try:
            raw_session_token, _ = create_session(
                user=user,
                settings=auth_settings,
                ip_address=get_client_ip(request, trusted_proxies=auth_settings.trusted_proxies),
                user_agent=request.headers.get('User-Agent'),
            )
        except Exception:
            log.exception('Creating session after password sign-in failed')
            request.errors.status = 503
            request.errors.add('identity subsystem', 'session-failed', 'Could not create session')
            return

        # Record the login only after the session exists. A failing audit record
        # must not invalidate an already created session.
        try:
            UserHistory(userid=user.userid, action='login').save()
        except Exception:
            log.exception('Failed to record password login in user history')

        set_session_cookie(request.response, raw_session_token, auth_settings, request=request)
        response = {
            'userid': user.userid,
            'username': user.username,
            'fullname': user.fullname,
            'tags': user.tags,
            'modules': user.modules,
        }
        return response

    request.errors.add('identity subsystem', 'authentication-failed', 'Authentication failed')


@identity_pwhash.decorator("get", accept="application/json")
def identity_pwhash_handler(request):
    """Hash a password."""

    password = request.matchdict.get('password')
    return User.crypt500(password)


def _extract_request_payload(request) -> dict:
    """Read request parameters from JSON body or form data."""
    content_type = (request.content_type or "").lower()
    if "application/json" in content_type:
        # A JSON body is authoritative. Malformed or non-object bodies yield an empty payload,
        # never the query parameters.
        try:
            body = getattr(request, "json_body", None)
            if body is None:
                body = request.json
        except (ValueError, AttributeError):
            return {}
        return body if isinstance(body, dict) else {}
    return dict(request.params)


@identity_magic_link.decorator("post")
def identity_magic_link_handler(request):
    """
    Request a passwordless email magic link.
    Returns a neutral success message to avoid leaking account existence.
    """
    auth_settings = AuthSettings.from_registry(request.registry)
    payload = _extract_request_payload(request)
    email = payload.get("email")
    came_from = to_local_path(payload.get("came_from"), request, auth_settings)

    # Check whether the feature is enabled before resolving the public base URL.
    if not auth_settings.magic_link_enabled:
        request.errors.status = 403
        request.errors.add("identity subsystem", MagicLinkDisabledError.code,
                           "Magic-link authentication is currently disabled.")
        return

    try:
        request_magic_link(
            email=email,
            settings=auth_settings,
            base_url=resolve_base_url(request, auth_settings),
            came_from=came_from,
            request_ip=get_client_ip(request, trusted_proxies=auth_settings.trusted_proxies),
            user_agent=request.headers.get("User-Agent"),
            request=request,
        )
    except InvalidEmailError as ex:
        request.errors.status = 400
        request.errors.add("identity subsystem", ex.code, ex.message)
        return
    except MagicLinkDisabledError as ex:
        request.errors.status = 403
        request.errors.add("identity subsystem", ex.code, ex.message)
        return
    except RateLimitExceededError as ex:
        request.errors.status = 429
        request.errors.add("identity subsystem", ex.code, ex.message)
        return
    except MagicLinkError as ex:
        request.errors.status = 503
        request.errors.add("identity subsystem", ex.code, ex.message)
        return

    return {
        "status": "ok",
        "message": "If the email address is valid, a sign-in link has been sent. "
                   "Please check your mailbox.",
    }


@identity_session.decorator("get")
def identity_session_handler(request):
    """
    Return the current user's authentication status and non-sensitive profile data.
    Also used by `nginx-auth` to validate native Pyramid session cookies.
    """
    user = getattr(request, "user", None)
    auth_session = getattr(request, "auth_session", None)
    if auth_session is not None and user is not None and user.is_authenticated and user.is_active:
        return {
            "authenticated": True,
            "user": user.to_public_dict(),
        }
    return {
        "authenticated": False,
        "user": None,
    }


@identity_logout.decorator("post")
def identity_logout_handler(request):
    """
    Revoke the current server-side session and clear the session cookie.
    """
    auth_settings = AuthSettings.from_registry(request.registry)
    raw_token = request.cookies.get(auth_settings.session_cookie_name)
    user = getattr(request, "user", None)

    # A failing revocation aborts the logout, the cookie stays until the session is actually revoked.
    if raw_token:
        revoke_session(raw_token)

    # The audit record must not prevent the browser from dropping the cookie.
    if user is not None and user.is_authenticated:
        try:
            UserHistory(userid=user.userid, action="logout").save()
        except Exception:
            log.exception("Failed to record logout in user history")

    clear_session_cookie(request.response, auth_settings, request=request)
    return {"status": "ok"}
