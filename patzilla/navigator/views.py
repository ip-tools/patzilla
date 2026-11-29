# -*- coding: utf-8 -*-
# (c) 2013-2026 Andreas Motl, Elmyra UG
import re
import os
import json
import base64
import binascii
import logging
from typing import Optional
from urllib.parse import parse_qs, urlencode, urlsplit

from fastapi import APIRouter, HTTPException, Request, Response
from fastapi.responses import FileResponse, RedirectResponse
from mongoengine.errors import NotUniqueError

from patzilla.util.config import asbool
from patzilla.util.date import today_iso, parse_weekrange, date_iso, week_iso, month_iso, year
from patzilla.util.render.phantomjs import render_pdf
from patzilla.util.text.format import slugify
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
from patzilla.util.web.identity.store import User, UserHistory
from patzilla.web.dependencies import CurrentUser, LenientBool, Params, State
from patzilla.web.templating import PageRenderer

log = logging.getLogger(__name__)

TEMPLATE_STANDALONE = 'patzilla.navigator:templates/standalone.html'
TEMPLATE_EMBEDDED = 'patzilla.navigator:templates/embedded.html'
TEMPLATE_HELP = 'patzilla.navigator:templates/help.html'
TEMPLATE_LOGIN = 'patzilla.navigator:templates/login.html'
TEMPLATE_MAGIC_LINK_VERIFY = 'patzilla.navigator:templates/magic-link-verify.html'
TEMPLATE_ADMIN_USER_CREATE = 'patzilla.navigator:templates/admin/user-create.html'
TEMPLATE_PORTFOLIO_DEMO = 'patzilla.navigator:templates/portfolio-demo.mako'


def navigator_standalone(request: Request, page: PageRenderer, pdf: str = ''):
    if pdf == 'true':
        return opspdf(request)
    return page.render(TEMPLATE_STANDALONE)


def navigator_embedded(page: PageRenderer):
    return page.render(TEMPLATE_EMBEDDED)


def patentview(request: Request, page: PageRenderer, field: str, value: str):

    params = dict(request.query_params)
    params['mode'] = 'liveview'
    params['context'] = 'viewer'

    payload = {
        'embed_options': json.dumps({
            'matchdict': {'field': field, 'value': value},
            'params': params,
        }),
    }
    return page.render(TEMPLATE_EMBEDDED, payload)


def opspdf(request: Request):
    name = 'ip-navigator-' + (request.query_params.get('query') or 'default')
    filename = slugify(name, strip_equals=False, lowercase=False)
    print_url = str(request.url).replace('pdf=true', 'mode=print')
    if request.headers.get('Host') == 'patentsearch.elmyra.de':
        print_url = print_url.replace('ops/browser', '')
    return Response(render_pdf(print_url), media_type='application/pdf',
                    headers={'Content-Disposition': 'inline; filename={0}.pdf'.format(filename)})


def navigator_vanity(request: Request, label: str):

    field = None
    value = None

    if label == 'today':
        field = 'publicationdate'
        value = today_iso()

    elif label == 'week':
        field = 'publicationdate'
        value = week_iso()

    elif label == 'month':
        field = 'publicationdate'
        value = month_iso()

    elif label == 'year':
        field = 'publicationdate'
        value = year()

    else:
        return get_redirect_query(request)

    query = compute_expression(field, value)
    log.info('vanity url: "{0}" => "{1}"'.format(label, query))

    return get_redirect_query(request, query)


def navigator_quick(request: Request, field: str, value: str, value2: Optional[str] = None):

    # Exclude access to JavaScript .map files, which would match otherwise.
    if value2 is not None and '.map' in request.url.path:
        raise HTTPException(404)

    # Compute query expression
    expression = compute_expression(field, value, value2, parameters=request.query_params)
    log.info('quick expression: {}'.format(expression))

    return get_redirect_query(request, expression)


def compute_expression(field, value, value2=None, **kwargs):

    # TODO: Refactor to "util" namespace

    if field == 'country':
        field = 'pn'

    if field in ['cl', 'ipc', 'ic', 'cpc', 'cpci', 'cpca']:
        value = value.replace('-', '/')

    quotable = True
    if field in ['pa', 'applicant']:
        if kwargs.get('parameters', {}).get('smart'):
            quotable = False

            # apply blacklist
            blacklist = [
                'GmbH & Co. KG',
                'GmbH',
                ' KG',
                ' AG',
                '& Co.',
            ]
            replacements = {
                ' and ': ' ',
                ' or ':  ' ',
                ' not ': ' ',
            }
            for black in blacklist:
                pattern = re.compile(re.escape(black), re.IGNORECASE)
                value = pattern.sub('', value).strip()
            for replacement_key, replacement_value in replacements.items():
                #value = value.replace(replacement_key, replacement_value)
                pattern = re.compile(replacement_key, re.IGNORECASE)
                value = pattern.sub(replacement_value, value).strip()

            # make query expression
            parts_raw = re.split('[ -]*', value)
            umlaut_map = {
                'ä': 'ae',
                'ö': 'oe',
                'ü': 'ue',
                'Ä': 'Ae',
                'Ö': 'Oe',
                'Ü': 'Ue',
                'ß': 'ss',
            }
            def replace_parts(thing):
                for umlaut, replacement in umlaut_map.items():
                    thing = thing.replace(umlaut, replacement)
                return thing

            parts = []
            for part in parts_raw:

                # "Alfred H. Schütte" => Alfred Schütte
                if re.match(r'^(\w\.)+$', part):
                    continue

                part_normalized = replace_parts(part)
                if part != part_normalized:
                    part = '({} or {})'.format(part, part_normalized)
                parts.append(part)

            value = ' and '.join(parts)
            #value = u'({})'.format(value)


    if quotable and ' ' in value:
        value = '"{0}"'.format(value)

    query = '{field}={value}'.format(**locals())

    if field in ['pd', 'publicationdate']:
        if 'W' in value:
            range = parse_weekrange(value)
            value = date_iso(range['begin'])
            value2 = date_iso(range['end'])

        if value2:
            query = '{field} within {value},{value2}'.format(**locals())

    return query


def get_redirect_query(request, expression=None, query_args=None):

    query_args = query_args or {}

    # FIXME: this is a hack
    path = '/'
    host = request.headers.get('Host', '')

    # TODO: at least look this up in development.ini
    if 'localhost:6543' in host:
        path = ''

    redirect_url = path
    if expression:
        query_args.update({'query': expression})

    if query_args:
        redirect_url += '?' + urlencode(query_args)

    return RedirectResponse(redirect_url, status_code=302)


def admin_user_create(request: Request, page: PageRenderer, params: Params):

    success = False
    success_message = ''
    error = False
    error_messages = []
    fullname = ''
    username = ''

    if request.method == 'POST':
        fullname = params.get('fullname', '').strip()
        username = params.get('username', '').strip().lower()
        password = params.get('password')

        if not fullname:
            error = True
            error_messages.append('Full name must not be empty.')

        if not username:
            error = True
            error_messages.append('Email address / Username must not be empty.')

        if not password:
            error = True
            error_messages.append('Password must not be empty.')

        if not error:
            user = User(username = username, password = password, fullname = fullname, tags = ['trial'])
            try:
                user.save()
                success = True
                success_message = 'User "%s" created.' % username

                fullname = ''
                username = ''

            except NotUniqueError as ex:
                error = True
                error_messages.append('User already exists: %s' % ex)

    tplvars = dict(params)
    tplvars.update({
        'username': username,
        'fullname': fullname,
        'success': asbool(success),
        'success_message': success_message,
        'error': asbool(error),
        'error_message': '<ul><li>' + '</li><li>'.join(error_messages) + '</li></ul>',
    })
    return page.render(TEMPLATE_ADMIN_USER_CREATE, tplvars)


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


def redirect_to_login(username, reason, came_from):
    """Redirect back to the login form with an error reason."""
    params = {'username': username or '', 'error': 'true', 'reason': reason}
    if came_from and came_from != '/':
        params['came_from'] = came_from
    return RedirectResponse('/login?' + urlencode(params), status_code=302)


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


def login_page(request: Request, page: PageRenderer, state: State, username: str = '', came_from: str = '',
               error: LenientBool = False, reason: str = ''):
    auth_settings = AuthSettings.from_registry(state)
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
            return redirect_to_login(username, reason, came_from)

        response = start_password_session(
            request, user, auth_settings, RedirectResponse(came_from, status_code=302))
        if response is None:
            return redirect_to_login(username, 'session-failed', came_from)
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
        return redirect_to_login('', 'login-failed', login_came_from(request, params, auth_settings))

    came_from = login_came_from(request, params, auth_settings)
    location = '/login'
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
        })


def logout_view(request: Request, state: State, user: CurrentUser):
    """
    Revoke active session cookie and redirect to the login page.
    """
    auth_settings = AuthSettings.from_registry(state)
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

    response = RedirectResponse('/login', status_code=302)
    clear_session_cookie(response, auth_settings, request=request)
    return response


def help(page: PageRenderer):
    return page.render(TEMPLATE_HELP)


def favicon_view():
    icon = os.path.join(os.path.dirname(__file__), 'static', 'favicon.ico')
    if os.path.isfile(icon):
        return FileResponse(icon)
    raise HTTPException(404)


def portfolio(page: PageRenderer):
    return page.render(TEMPLATE_PORTFOLIO_DEMO)


# Routes of the navigator pages, in matching order.
router = APIRouter(prefix='/navigator', include_in_schema=False)
router.add_api_route('/favicon.ico', favicon_view, name='favicon')
router.add_api_route('/admin/user/create', admin_user_create, methods=['GET', 'POST'], name='admin-user-create')
router.add_api_route('/login', login_page, name='login')
router.add_api_route('/auth', auth_view, methods=['GET', 'POST'], name='auth')
router.add_api_route('/auth/magic/verify', auth_magic_verify, methods=['GET', 'POST'], name='auth-magic-verify')
router.add_api_route('/logout', logout_view, name='logout')
router.add_api_route('/help/hotkeys', help, name='help-hotkeys')
router.add_api_route('/help/ificlaims', help, name='help-ificlaims')
router.add_api_route('/', navigator_standalone, name='patentsearch')
router.add_api_route('/embed/item', navigator_embedded, name='embedded-item')
router.add_api_route('/embed/list', navigator_embedded, name='embedded-list')
router.add_api_route('/view/{field}/{value}', patentview, name='patentview')
router.add_api_route('/{label}', navigator_vanity, name='patentsearch-vanity')
router.add_api_route('/{field}/{value}', navigator_quick, name='patentsearch-quick')
router.add_api_route('/{field}/{value}/{value2}', navigator_quick, name='patentsearch-quick2')

root_router = APIRouter(include_in_schema=False)
root_router.add_api_route('/auth', auth_view, methods=['GET', 'POST'], name='auth-root')
root_router.add_api_route('/auth/magic/verify', auth_magic_verify, methods=['GET', 'POST'], name='auth-magic-verify-root')
root_router.add_api_route('/logout', logout_view, name='logout-root')
root_router.add_api_route('/portfolio-demo', portfolio, name='portfolio-demo')
