# -*- coding: utf-8 -*-
# (c) 2014-2026 Andreas Motl, Elmyra UG
import logging
from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response

from patzilla.access.generic.exceptions import ServiceError
from patzilla.util.web.identity.config import AuthSettings
from patzilla.util.web.identity.magic_link import (
    InvalidEmailError,
    MagicLinkDisabledError,
    MagicLinkError,
    MagicLinkMail,
    RateLimitExceededError,
    get_client_ip,
    request_magic_link,
    resolve_base_url,
    to_local_path,
)
from patzilla.util.web.identity.session import (
    clear_session_cookie,
    create_session,
    revoke_session,
    set_session_cookie,
)
from patzilla.util.web.identity.store import User, UserHistory
from patzilla.web.dependencies import CurrentUser, State, Vendor

log = logging.getLogger(__name__)

router = APIRouter(tags=["identity"])


def get_auth_settings(state: State) -> AuthSettings:
    return AuthSettings.from_registry(state)


Auth = Annotated[AuthSettings, Depends(get_auth_settings)]


async def get_payload(request: Request) -> dict:
    """Read request parameters from JSON body or form data."""
    content_type = (request.headers.get("content-type") or "").lower()
    if "application/json" in content_type:
        try:
            body = await request.json()
        except ValueError:
            return {}
        return body if isinstance(body, dict) else {}
    if content_type.startswith(("application/x-www-form-urlencoded", "multipart/form-data")):
        return dict(await request.form())
    return dict(request.query_params)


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
@router.post("/api/identity/auth", name="identity-auth", summary="Identity service: perform authentication")
def identity_auth_handler(request: Request, response: Response, auth_settings: Auth,
                          payload: Annotated[dict, Depends(get_payload)]) -> dict:
    """
    Authenticate a user with username and password and create a server-side session.

    The response carries the `patzilla_session` cookie. Kept for API clients;
    the browser login form and HTTP Basic authentication use `/auth`.
    """

    # Requests without a Content-Type header must not smuggle a JSON body past the
    # media-type allow-list, so a cross-site request cannot authenticate a session.
    content_type = (request.headers.get("content-type") or "").split(";", 1)[0].strip().lower()
    if content_type != "application/json":
        raise ServiceError("header", "Content-Type",
                           "Content-Type header must be application/json", status_code=415)

    try:
        username = payload["username"].lower()
        password = payload["password"]
        assert len(username) > 0
        assert len(password) > 0
    except (KeyError, AttributeError, AssertionError, TypeError, ValueError):
        raise ServiceError("identity subsystem", "authentication-failed", "Incomplete credentials")

    user, _ = authenticate_password(username, password)
    if user is None:
        raise ServiceError("identity subsystem", "authentication-failed", "Authentication failed")

    try:
        raw_session_token, _ = create_session(
            user=user,
            settings=auth_settings,
            ip_address=get_client_ip(request, trusted_proxies=auth_settings.trusted_proxies),
            user_agent=request.headers.get("User-Agent"),
        )
    except Exception:
        log.exception("Creating session after password sign-in failed")
        raise ServiceError("identity subsystem", "session-failed", "Could not create session", status_code=503)

    # Record the login only after the session exists. A failing audit record
    # must not invalidate an already created session.
    try:
        UserHistory(userid=user.userid, action="login").save()
    except Exception:
        log.exception("Failed to record password login in user history")

    set_session_cookie(response, raw_session_token, auth_settings, request=request)
    return {
        "userid": user.userid,
        "username": user.username,
        "fullname": user.fullname,
        "tags": user.tags,
        "modules": user.modules,
    }


@router.get("/api/identity/pwhash/{password}", name="identity-pwhash", summary="Identity service: hash password")
def identity_pwhash_handler(password: str):
    """Hash a password."""
    return User.crypt500(password)


@router.post("/api/identity/magic-link", name="identity-magic-link",
             summary="Identity service: request an email magic-link for passwordless authentication")
def identity_magic_link_handler(request: Request, state: State, vendor: Vendor, auth_settings: Auth,
                                payload: Annotated[dict, Depends(get_payload)]):
    """
    Request a passwordless email magic link.
    Returns a neutral success message to avoid leaking account existence.
    """
    came_from = to_local_path(payload.get("came_from"), request, auth_settings)

    # Check whether the feature is enabled before resolving the public base URL.
    if not auth_settings.magic_link_enabled:
        raise ServiceError("identity subsystem", MagicLinkDisabledError.code,
                           "Magic-link authentication is currently disabled.", status_code=403)

    try:
        request_magic_link(
            email=payload.get("email"),
            settings=auth_settings,
            base_url=resolve_base_url(request, auth_settings),
            came_from=came_from,
            request_ip=get_client_ip(request, trusted_proxies=auth_settings.trusted_proxies),
            user_agent=request.headers.get("User-Agent"),
            mail=MagicLinkMail.from_settings(state.application_settings, vendor),
        )
    except InvalidEmailError as ex:
        raise ServiceError("identity subsystem", ex.code, ex.message, status_code=400)
    except MagicLinkDisabledError as ex:
        raise ServiceError("identity subsystem", ex.code, ex.message, status_code=403)
    except RateLimitExceededError as ex:
        raise ServiceError("identity subsystem", ex.code, ex.message, status_code=429)
    except MagicLinkError as ex:
        raise ServiceError("identity subsystem", ex.code, ex.message, status_code=503)

    return {
        "status": "ok",
        "message": "If the email address is valid, a sign-in link has been sent. "
                   "Please check your mailbox.",
    }


@router.get("/api/identity/session", name="identity-session",
            summary="Identity service: inspect current authentication session")
def identity_session_handler(request: Request, user: CurrentUser):
    """
    Return the current user's authentication status and non-sensitive profile data.
    Also used by `nginx-auth` to validate session cookies.
    """
    auth_session = request.scope.get("auth_session")
    if auth_session is not None and user is not None and user.is_authenticated and user.is_active:
        return {
            "authenticated": True,
            "user": user.to_public_dict(),
        }
    return {
        "authenticated": False,
        "user": None,
    }


@router.post("/api/identity/logout", name="identity-logout",
             summary="Identity service: revoke current authentication session")
def identity_logout_handler(request: Request, response: Response, user: CurrentUser, auth_settings: Auth):
    """
    Revoke the current server-side session and clear the session cookie.
    """
    raw_token = request.cookies.get(auth_settings.session_cookie_name)

    # A failing revocation aborts the logout, the cookie stays until the session is actually revoked.
    if raw_token:
        revoke_session(raw_token)

    # The audit record must not prevent the browser from dropping the cookie.
    if user is not None and user.is_authenticated:
        try:
            UserHistory(userid=user.userid, action="logout").save()
        except Exception:
            log.exception("Failed to record logout in user history")

    clear_session_cookie(response, auth_settings, request=request)
    return {"status": "ok"}
