# -*- coding: utf-8 -*-
# (c) 2026 Andreas Motl <andreas.motl@ip-tools.org>
import logging

from starlette.concurrency import run_in_threadpool
from starlette.datastructures import Headers
from starlette.requests import HTTPConnection
from starlette.responses import Response
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from patzilla.util.web.identity.config import AuthSettings
from patzilla.util.web.identity.session import authenticate_session, clear_session_cookie, set_session_cookie
from patzilla.util.web.identity.store import User

log = logging.getLogger(__name__)

SESSION_INTROSPECTION_PATH = "/api/identity/session"


class SessionAuthMiddleware:
    """
    Resolve the requesting user into `scope["user"]` (`request.user`), in this order:

    1. Reverse-proxy `X-User-Id` header from a configured trusted proxy, e.g. from `nginx-auth`.
    2. HttpOnly session cookie, validated against `UserSession`, with sliding renewal.
    3. Anonymous `User()`.

    Renewed session cookies are sent with the response, invalid ones are cleared.
    The introspection endpoint always validates the cookie itself, so a forged header
    cannot make it report an authenticated user.
    """

    def __init__(self, app: ASGIApp, skip_prefixes=("/static/",)):
        self.app = app
        self.skip_prefixes = skip_prefixes

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or scope["path"].startswith(self.skip_prefixes):
            await self.app(scope, receive, send)
            return

        conn = HTTPConnection(scope)
        settings = AuthSettings.from_registry(scope["app"].state.patzilla)
        user, auth_session, cookie_headers = await run_in_threadpool(resolve_user, conn, settings)
        scope["user"] = user
        scope["auth_session"] = auth_session

        async def send_wrapper(message: Message) -> None:
            if message["type"] == "http.response.start" and cookie_headers:
                headers = list(message.get("headers", []))
                # Do not overwrite a session cookie that the view has set already, e.g. on login.
                if not response_sets_session_cookie(headers, settings.session_cookie_name):
                    headers += cookie_headers
                message["headers"] = headers
            await send(message)

        await self.app(scope, receive, send_wrapper)


def resolve_user(conn: HTTPConnection, settings: AuthSettings):
    """Return `(user, auth_session, set_cookie_headers)`."""
    proxy_user, proxy_authoritative = _proxy_user(conn, settings)
    if proxy_authoritative:
        # The edge already performed the single session lookup and forwarded the
        # resulting identity. No cookie validation here.
        return proxy_user, None, []

    raw_token = conn.cookies.get(settings.session_cookie_name)
    if raw_token:
        transient_error = False
        try:
            user, session, renewed = authenticate_session(raw_token, settings)
        except Exception:
            # Operational error (e.g. database unavailable): the session may still be valid.
            log.exception("Failed to authenticate session cookie")
            user, session, renewed = None, None, False
            transient_error = True

        if user is not None and session is not None:
            cookie_headers = []
            if renewed:
                cookies = Response()
                set_session_cookie(cookies, raw_token, settings, request=conn)
                cookie_headers = _set_cookie_headers(cookies.headers)
            return user, session, cookie_headers

        # Clear invalid / expired / revoked session cookie. Keep it on operational errors.
        if not transient_error:
            cookies = Response()
            clear_session_cookie(cookies, settings, request=conn)
            return User(), None, _set_cookie_headers(cookies.headers)

    return User(), None, []


def _proxy_user(conn: HTTPConnection, settings: AuthSettings):
    """
    Resolve the identity asserted by a trusted reverse proxy.

    Returns `(user, authoritative)`. `authoritative` is True when the request
    came from a configured trusted proxy and carried an `X-User-Id` header.
    A missing or inactive user then yields an anonymous placeholder.
    """
    if conn.url.path.rstrip("/") == SESSION_INTROSPECTION_PATH:
        return None, False

    userid = conn.headers.get("X-User-Id")
    if not userid:
        return None, False

    # Only trust the header from a configured proxy. `nginx-auth` overwrites it
    # on every proxied request, so clients cannot inject their own user id.
    if getattr(conn.client, "host", None) not in settings.trusted_proxies:
        return None, False

    user = User.objects(userid=userid).first()  # ty: ignore[unresolved-attribute]
    if user is None or not user.is_active:
        return User(), True
    return user, True


def response_sets_session_cookie(headers, cookie_name: str) -> bool:
    """Whether raw ASGI response headers already set the session cookie."""
    prefix = f"{cookie_name}=".encode("latin-1")
    return any(key.lower() == b"set-cookie" and value.startswith(prefix) for key, value in headers)


def _set_cookie_headers(headers: Headers):
    return [(key, value) for key, value in headers.raw if key == b"set-cookie"]
