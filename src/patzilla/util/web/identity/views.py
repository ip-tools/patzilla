# -*- coding: utf-8 -*-
# (c) 2013-2026 Andreas Motl, Elmyra UG
import base64
import binascii
import logging
from urllib.parse import parse_qs, urlencode, urlsplit

from fastapi import Request, Response
from fastapi.responses import RedirectResponse

from patzilla.util.web.identity.config import AuthSettings
from patzilla.util.web.identity.magic_link import (
    MagicLinkError,
    consume_magic_link,
    get_client_ip,
    inspect_magic_link_token,
    is_same_site_request,
    record_login,
    sanitize_redirect_url,
    to_local_path,
)
from patzilla.util.web.identity.service import authenticate_password
from patzilla.util.web.identity.session import (
    clear_session_cookie,
    create_session,
    revoke_session,
    set_session_cookie,
)
from patzilla.util.web.identity.store import UserHistory
from patzilla.web.dependencies import CurrentUser, LenientBool, Params, State
from patzilla.web.templating import PageRenderer

log = logging.getLogger(__name__)

TEMPLATE_LOGIN = 'patzilla.navigator:templates/login.html'
TEMPLATE_MAGIC_LINK_VERIFY = 'patzilla.navigator:templates/magic-link-verify.html'


def basic_credentials(request: Request):
    """Extract HTTP Basic credentials, returning `None` for missing or malformed input."""
    header = request.headers.get('Authorization', '')
    if not header.startswith('Basic '):
        return None

    try:
        decoded = base64.b64decode(header[6:].strip(), validate=True).decode('utf-8')
    except (binascii.Error, UnicodeDecodeError, ValueError):
        return None

    if ':' not in decoded:
        return None

    return decoded.split(':', 1)


def basic_auth_challenge():
    """Respond with an HTTP Basic challenge, mirroring the former nginx-auth behavior."""
    return Response(
        content='401 Unauthorized',
        status_code=401,
        media_type='text/plain',
        headers={'WWW-Authenticate': 'Basic realm=""'},
    )


def login_came_from(request: Request, params: dict, auth_settings: AuthSettings):
    """
    Determine the safe post-login target from the form, the original request, or the referer.
    """
    came_from = None
    if request.method == 'POST':
        came_from = params.get('came_from')
    if not came_from:
        came_from = params.get('came_from')
    if not came_from:
        referer = request.headers.get('Referer')
        if referer:
            try:
                values = parse_qs(urlsplit(referer).query).get('came_from')
            except ValueError:
                values = None
            if values:
                came_from = values[0]

    return sanitize_redirect_url(to_local_path(came_from, request, auth_settings), default='/')


def redirect_to_login(username, reason, came_from, login_url):
    """Redirect back to the login form with an error reason."""
    params = {'username': username or '', 'error': 'true', 'reason': reason}
    if came_from and came_from != '/':
        params['came_from'] = came_from
    return RedirectResponse(login_url + '?' + urlencode(params), status_code=302)


def start_password_session(request, user, auth_settings, response):
    """
    Create a server-side session for a password login and attach the cookie.
    Returns the response, or `None` when session creation failed.
    """
    try:
        raw_session_token, _ = create_session(
            user=user,
            settings=auth_settings,
            ip_address=get_client_ip(request, trusted_proxies=auth_settings.trusted_proxies),
            user_agent=request.headers.get('User-Agent'),
        )
    except Exception:
        log.exception('Creating session after password sign-in failed')
        return None

    # Record the login only after the session exists. A failing audit record
    # must not invalidate an already created session.
    try:
        UserHistory(userid=user.userid, action='login').save()
    except Exception:
        log.exception('Failed to record password login in user history')

    set_session_cookie(response, raw_session_token, auth_settings, request=request)
    return response


def login_view(request: Request, page: PageRenderer, state: State, username: str = '', came_from: str = '',
               error: LenientBool = False, reason: str = ''):
    auth_settings = AuthSettings.from_registry(state)
    came_from = came_from or auth_settings.public_base_url
    tplvars = {
        'username': username,
        'came_from': sanitize_redirect_url(to_local_path(came_from, request, auth_settings), default=''),
        'error': error,
        'reason': reason,
        'magic_link_enabled': auth_settings.magic_link_enabled,
    }
    return page.render(TEMPLATE_LOGIN, tplvars)


def auth_view(request: Request, state: State, params: Params):
    """
    Password sign-in endpoint for the login form and HTTP Basic authentication.

    `nginx-auth` rewrites unauthenticated page requests to `/auth`. This view
    decides whether to challenge for HTTP Basic credentials or redirect to the
    login form, so the authentication mode lives in the application.
    """
    auth_settings = AuthSettings.from_registry(state)
    login_url = auth_settings.public_base_url + '/login'
    form_login = (
        request.method == 'POST'
        and 'username' in params
        and 'password' in params
    )

    if form_login:
        username = params.get('username', '')
        password = params.get('password', '')
        came_from = login_came_from(request, params, auth_settings)

        user, reason = authenticate_password(username, password)
        if user is None:
            return redirect_to_login(username, reason, came_from, login_url)

        response = start_password_session(
            request, user, auth_settings, RedirectResponse(came_from, status_code=302))
        if response is None:
            return redirect_to_login(username, 'session-failed', came_from, login_url)
        return response

    if auth_settings.basic_auth_enabled:
        credentials = basic_credentials(request)
        if credentials is None:
            return basic_auth_challenge()

        username, password = credentials
        user, _ = authenticate_password(username, password)
        if user is None:
            return basic_auth_challenge()

        response = Response(
            content="<html><head><script>location.reload()</script></head></html>",
            media_type='text/html',
        )
        response = start_password_session(request, user, auth_settings, response)
        if response is None:
            return Response(
                content='Sign-in failed. Please try again later.',
                status_code=503,
                media_type='text/plain',
            )
        return response

    if request.method == 'POST':
        # A protected non-form request was rewritten to `/auth`; send the browser
        # to the login form instead of treating the request body as credentials.
        return redirect_to_login('', 'login-failed', login_came_from(request, params, auth_settings), login_url)

    came_from = login_came_from(request, params, auth_settings)
    location = login_url
    if came_from != '/':
        location += '?' + urlencode({'came_from': came_from})
    return RedirectResponse(location, status_code=302)


def auth_magic_verify(request: Request, page: PageRenderer, state: State, params: Params):
    """
    Two-step magic-link verification endpoint protecting against email link scanners:
    - GET: validates token read-only and renders a confirmation form.
    - POST: atomically consumes the token, provisions/updates the user, creates a
      server-side session, sets the HttpOnly cookie, and redirects.
    """
    auth_settings = AuthSettings.from_registry(state)

    if request.method == 'POST':
        raw_token = params.get('token', '').strip()

        # Consuming a token logs the browser in. Refuse submissions initiated from other sites (CSRF).
        if not is_same_site_request(request, auth_settings):
            return page.render(TEMPLATE_MAGIC_LINK_VERIFY, {
                'token': '',
                'email': '',
                'valid': False,
                'error': True,
                'error_code': 'cross-site-request',
                'error_message': 'This sign-in request was rejected.',
                'magic_link_enabled': auth_settings.magic_link_enabled,
                'public_base_url': auth_settings.public_base_url,
            })

        try:
            user, redirect_url = consume_magic_link(raw_token, auth_settings)
        except MagicLinkError as ex:
            return page.render(TEMPLATE_MAGIC_LINK_VERIFY, {
                'token': '',
                'email': '',
                'valid': False,
                'error': True,
                'error_code': ex.code,
                'error_message': ex.message,
                'magic_link_enabled': auth_settings.magic_link_enabled,
                'public_base_url': auth_settings.public_base_url,
            })
        except Exception:
            # Persistence failed after the token was claimed. The token stays used, the user gets a new link.
            log.exception('Consuming magic link failed')
            return page.render(TEMPLATE_MAGIC_LINK_VERIFY, {
                'token': '',
                'email': '',
                'valid': False,
                'error': True,
                'error_code': 'session-failed',
                'error_message': 'Sign-in could not be completed. Please request a new sign-in link.',
                'magic_link_enabled': auth_settings.magic_link_enabled,
                'public_base_url': auth_settings.public_base_url,
            })

        # The token is claimed now. If the session cannot be created, it stays claimed,
        # so the user needs a replacement link.
        try:
            raw_session_token, _ = create_session(
                user=user,
                settings=auth_settings,
                ip_address=get_client_ip(request, trusted_proxies=auth_settings.trusted_proxies),
                user_agent=request.headers.get('User-Agent'),
            )
        except Exception:
            log.exception('Creating session after magic-link sign-in failed')
            return page.render(TEMPLATE_MAGIC_LINK_VERIFY, {
                'token': '',
                'email': '',
                'valid': False,
                'error': True,
                'error_code': 'session-failed',
                'error_message': 'Sign-in could not be completed. Please request a new sign-in link.',
                'magic_link_enabled': auth_settings.magic_link_enabled,
                'public_base_url': auth_settings.public_base_url,
            })

        # Record the login only after the session exists.
        record_login(user)

        response = RedirectResponse(redirect_url, status_code=302)
        set_session_cookie(response, raw_session_token, auth_settings, request=request)
        return response

    # GET: read-only inspection (does not consume the token).
    raw_token = params.get('token', '').strip()
    if not auth_settings.magic_link_enabled:
        return page.render(TEMPLATE_MAGIC_LINK_VERIFY, {
            'token': '',
            'email': '',
            'valid': False,
            'error': True,
            'error_code': 'magic-link-disabled',
            'error_message': 'Magic-link authentication is currently disabled.',
            'magic_link_enabled': False,
            'public_base_url': auth_settings.public_base_url,
        })

    try:
        token_doc = inspect_magic_link_token(raw_token)
        return page.render(TEMPLATE_MAGIC_LINK_VERIFY, {
            'token': raw_token,
            'email': token_doc.email,
            'valid': True,
            'error': False,
            'error_code': '',
            'error_message': '',
            'magic_link_enabled': True,
            'public_base_url': auth_settings.public_base_url,
        })
    except MagicLinkError as ex:
        return page.render(TEMPLATE_MAGIC_LINK_VERIFY, {
            'token': '',
            'email': '',
            'valid': False,
            'error': True,
            'error_code': ex.code,
            'error_message': ex.message,
            'magic_link_enabled': True,
            'public_base_url': auth_settings.public_base_url,
        })


def logout_view(request: Request, state: State, user: CurrentUser):
    """
    Revoke active session cookie and redirect to the login page.
    """
    auth_settings = AuthSettings.from_registry(state)
    login_url = auth_settings.public_base_url + '/login'
    raw_token = request.cookies.get(auth_settings.session_cookie_name)

    # A failing revocation is reported, it is not treated as a successful logout.
    if raw_token:
        revoke_session(raw_token)

    # The audit record must not prevent the redirect and the cookie deletion.
    if user is not None and user.is_authenticated:
        try:
            UserHistory(userid=user.userid, action='logout').save()
        except Exception:
            log.exception('Failed to record logout in user history')

    response = RedirectResponse(login_url, status_code=302)
    clear_session_cookie(response, auth_settings, request=request)
    return response
