# -*- coding: utf-8 -*-
# (c) 2013-2017 Andreas Motl, Elmyra UG
import base64
import binascii
import re
import os
import json
import logging
from urllib.parse import parse_qs, urlsplit

from pkg_resources import resource_filename
from mongoengine.errors import NotUniqueError
from pyramid.encode import urlencode
from pyramid.httpexceptions import HTTPFound, HTTPNotFound, HTTPUnauthorized
from pyramid.response import FileResponse, Response
from pyramid.settings import asbool
from pyramid.view import view_config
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

log = logging.getLogger(__name__)


def includeme(config):

    # serve favicon.ico
    # http://docs.pylonsproject.org/projects/pyramid/en/latest/narr/assets.html#registering-a-view-callable-to-serve-a-static-asset
    config.add_route('favicon', '/favicon.ico')
    config.add_view('patzilla.navigator.views.favicon_view', route_name='favicon')

    # serve admin page
    config.add_route('admin-user-create', '/admin/user/create')

    # serve login and auth pages
    config.add_route('login', '/login')
    config.add_route('auth', '/auth')
    config.add_route('auth-magic-verify', '/auth/magic/verify')
    config.add_route('logout', '/logout')

    # serve help pages
    config.add_route('help-hotkeys', '/help/hotkeys')
    config.add_route('help-ificlaims', '/help/ificlaims')

    # serve application
    config.add_route('patentsearch', '/')

    # serve web components
    config.add_route('embedded-item', '/embed/item')
    config.add_route('embedded-list', '/embed/list')

    # public
    config.add_route('patentview',          '/view/{field}/{value}')

    # vanity-/shortcut urls
    config.add_route('patentsearch-vanity', '/{label}')
    config.add_route('patentsearch-quick',  '/{field}/{value}')
    config.add_route('patentsearch-quick2', '/{field}/{value}/{value2}', path_info=r'^(?!.*\.map).*$')

    # Remark:
    # At route "patentsearch-quick2", exclude access to javascript .map files. Otherwise, these would match.
    #
    # Example::
    #
    #   $ curl --silent -i http://localhost:6543/static/jquery/jquery.min.map | grep Location
    #   Location: http://localhost:6543?query=static%3Djquery
    #
    # Negative lookahead to the rescue:
    # http://stackoverflow.com/questions/1240275/how-to-negate-specific-word-in-regex/1240365#1240365

@view_config(route_name='patentsearch', renderer='patzilla.navigator:templates/standalone.html')
def navigator_standalone(request):
    return {}

@view_config(route_name='embedded-item', renderer='patzilla.navigator:templates/embedded.html')
@view_config(route_name='embedded-list', renderer='patzilla.navigator:templates/embedded.html')
def navigator_embedded(request):
    return {}

@view_config(route_name='patentview', renderer='patzilla.navigator:templates/embedded.html')
def patentview(request):

    matchdict = request.matchdict.copy()
    params = request.params.copy()

    params['mode'] = 'liveview'
    params['context'] = 'viewer'

    payload = {
        'embed_options': json.dumps({
            'matchdict': dict(matchdict),
            'params': dict(params),
        }),
    }
    return payload

@view_config(route_name='patentsearch', request_param="pdf=true", renderer='pdf')
def opspdf(request):
    name = 'ip-navigator-' + (request.params.get('query') or 'default')
    filename = slugify(name, strip_equals=False, lowercase=False)
    suffix = '.pdf'
    request.response.headers['Content-Disposition'] = 'inline; filename={filename}{suffix}'.format(**locals())
    print_url = request.url.replace('pdf=true', 'mode=print')
    if request.headers.get('Host') == 'patentsearch.elmyra.de':
        print_url = print_url.replace('ops/browser', '')
    return render_pdf(print_url)

@view_config(route_name='patentsearch-vanity')
def navigator_vanity(request):
    label = request.matchdict.get('label')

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

@view_config(route_name='patentsearch-quick')
@view_config(route_name='patentsearch-quick2')
def navigator_quick(request):
    field = request.matchdict.get('field')
    value = request.matchdict.get('value')
    value2 = request.matchdict.get('value2')

    # Compute query expression
    expression = compute_expression(field, value, value2, parameters=request.params)
    print('quick expression:', expression)

    #return get_redirect_query(request, expression, query_args=query_args)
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

    # FIXME: does not work due reverse proxy anomalies, tune it to make it work!
    #query = '{field}={value}'.format(**locals())
    #return HTTPFound(location=request.route_url('patentsearch', _query={'query': query}))

    # FIXME: this is a hack
    path = '/'
    host = request.headers.get('Host')

    # TODO: at least look this up in development.ini
    if 'localhost:6543' in host:
        path = ''

    redirect_url = path
    if expression:
        query_args.update({'query': expression})

    if query_args:
        redirect_url += '?' + urlencode(query_args)

    return HTTPFound(redirect_url)


@view_config(route_name='admin-user-create', renderer='patzilla.navigator:templates/admin/user-create.html')
def admin_user_create(request):

    success = False
    success_message = ''
    error = False
    error_messages = []

    if request.method == 'POST':
        fullname = request.params.get('fullname').strip()
        username = request.params.get('username').strip().lower()
        password = request.params.get('password')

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

    tplvars = {
        'username': '',
        'fullname': '',
        'success': success,
        'success_message': success_message,
        'error': error,
        'error_message': '<ul><li>' + '</li><li>'.join(error_messages) + '</li></ul>',
    }

    tplvars.update(dict(request.params))
    tplvars.update(**locals())

    tplvars['success'] = asbool(tplvars['success'])
    tplvars['error'] = asbool(tplvars['error'])
    return tplvars

@view_config(route_name='login', renderer='patzilla.navigator:templates/login.html')
def login_page(request):
    auth_settings = AuthSettings.from_registry(request.registry)
    tplvars = {
        'username': request.params.get('username', ''),
        'came_from': sanitize_redirect_url(
            to_local_path(request.params.get('came_from', ''), request, auth_settings), default=''),
        'error': asbool(request.params.get('error')),
        'reason': request.params.get('reason', ''),
        'magic_link_enabled': auth_settings.magic_link_enabled,
    }
    return tplvars


def _basic_credentials(request):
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


def _basic_auth_challenge():
    """Respond with an HTTP Basic challenge, mirroring the former nginx-auth behavior."""
    response = HTTPUnauthorized()
    response.headers['WWW-Authenticate'] = 'Basic realm=""'
    response.content_type = 'text/plain'
    response.text = '401 Unauthorized'
    return response


def _login_came_from(request, auth_settings):
    """
    Determine the safe post-login target from the form, the original request, or the referer.
    """
    came_from = None
    if request.method == 'POST':
        came_from = request.POST.get('came_from')
    if not came_from:
        came_from = request.params.get('came_from')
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


def _redirect_to_login(username, reason, came_from):
    """Redirect back to the login form with an error reason."""
    params = {'username': username or '', 'error': 'true', 'reason': reason}
    if came_from and came_from != '/':
        params['came_from'] = came_from
    return HTTPFound(location='/login?' + urlencode(params))


def _start_password_session(request, user, auth_settings, response):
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


@view_config(route_name='auth')
@view_config(route_name='auth-root')
def auth_view(request):
    """
    Password sign-in endpoint for the login form and HTTP Basic authentication.

    `nginx-auth` rewrites unauthenticated page requests to `/auth`. This view
    decides whether to challenge for HTTP Basic credentials or redirect to the
    login form, so the authentication mode lives in the application.
    """
    auth_settings = AuthSettings.from_registry(request.registry)
    form_login = (
        request.method == 'POST'
        and 'username' in request.POST
        and 'password' in request.POST
    )

    if form_login:
        username = request.POST.get('username', '')
        password = request.POST.get('password', '')
        came_from = _login_came_from(request, auth_settings)

        user, reason = authenticate_password(username, password)
        if user is None:
            return _redirect_to_login(username, reason, came_from)

        response = _start_password_session(
            request, user, auth_settings, HTTPFound(location=came_from))
        if response is None:
            return _redirect_to_login(username, 'session-failed', came_from)
        return response

    if auth_settings.basic_auth_enabled:
        credentials = _basic_credentials(request)
        if credentials is None:
            return _basic_auth_challenge()

        username, password = credentials
        user, _ = authenticate_password(username, password)
        if user is None:
            return _basic_auth_challenge()

        response = Response(
            body="<html><head><script>location.reload()</script></head></html>",
            content_type='text/html',
        )
        response = _start_password_session(request, user, auth_settings, response)
        if response is None:
            return Response(
                body='Sign-in failed. Please try again later.',
                status=503,
                content_type='text/plain',
            )
        return response

    if request.method == 'POST':
        # A protected non-form request was rewritten to `/auth`; send the browser
        # to the login form instead of treating the request body as credentials.
        return _redirect_to_login('', 'login-failed', _login_came_from(request, auth_settings))

    came_from = _login_came_from(request, auth_settings)
    location = '/login'
    if came_from != '/':
        location += '?' + urlencode({'came_from': came_from})
    return HTTPFound(location=location)


@view_config(route_name='auth-magic-verify', renderer='patzilla.navigator:templates/magic-link-verify.html')
@view_config(route_name='auth-magic-verify-root', renderer='patzilla.navigator:templates/magic-link-verify.html')
def auth_magic_verify(request):
    """
    Two-step magic-link verification endpoint protecting against email link scanners:
    - GET: validates token read-only and renders a confirmation form.
    - POST: atomically consumes the token, provisions/updates the user, creates a
      server-side session, sets the HttpOnly cookie, and redirects.
    """
    auth_settings = AuthSettings.from_registry(request.registry)

    if request.method == 'POST':
        raw_token = request.POST.get('token', '').strip()

        # Consuming a token logs the browser in. Refuse submissions initiated from other sites (CSRF).
        if not is_same_site_request(request, auth_settings):
            return {
                'token': '',
                'email': '',
                'valid': False,
                'error': True,
                'error_code': 'cross-site-request',
                'error_message': 'This sign-in request was rejected.',
                'magic_link_enabled': auth_settings.magic_link_enabled,
            }

        try:
            user, redirect_url = consume_magic_link(raw_token, auth_settings)
        except MagicLinkError as ex:
            return {
                'token': '',
                'email': '',
                'valid': False,
                'error': True,
                'error_code': ex.code,
                'error_message': ex.message,
                'magic_link_enabled': auth_settings.magic_link_enabled,
            }
        except Exception:
            # Persistence failed after the token was claimed. The token stays used, the user gets a new link.
            log.exception('Consuming magic link failed')
            return {
                'token': '',
                'email': '',
                'valid': False,
                'error': True,
                'error_code': 'session-failed',
                'error_message': 'Sign-in could not be completed. Please request a new sign-in link.',
                'magic_link_enabled': auth_settings.magic_link_enabled,
            }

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
            return {
                'token': '',
                'email': '',
                'valid': False,
                'error': True,
                'error_code': 'session-failed',
                'error_message': 'Sign-in could not be completed. Please request a new sign-in link.',
                'magic_link_enabled': auth_settings.magic_link_enabled,
            }

        # Record the login only after the session exists.
        record_login(user)

        response = HTTPFound(location=redirect_url)
        set_session_cookie(response, raw_session_token, auth_settings, request=request)
        return response

    # GET: read-only inspection (does not consume the token).
    raw_token = request.params.get('token', '').strip()
    if not auth_settings.magic_link_enabled:
        return {
            'token': '',
            'email': '',
            'valid': False,
            'error': True,
            'error_code': 'magic-link-disabled',
            'error_message': 'Magic-link authentication is currently disabled.',
            'magic_link_enabled': False,
        }

    try:
        token_doc = inspect_magic_link_token(raw_token)
        return {
            'token': raw_token,
            'email': token_doc.email,
            'valid': True,
            'error': False,
            'error_code': '',
            'error_message': '',
            'magic_link_enabled': True,
        }
    except MagicLinkError as ex:
        return {
            'token': '',
            'email': '',
            'valid': False,
            'error': True,
            'error_code': ex.code,
            'error_message': ex.message,
            'magic_link_enabled': True,
        }


@view_config(route_name='logout')
@view_config(route_name='logout-root')
def logout_view(request):
    """
    Revoke active session cookie and redirect to the login page.
    """
    auth_settings = AuthSettings.from_registry(request.registry)
    raw_token = request.cookies.get(auth_settings.session_cookie_name)
    user = getattr(request, 'user', None)

    # A failing revocation is reported, it is not treated as a successful logout.
    if raw_token:
        revoke_session(raw_token)

    # The audit record must not prevent the redirect and the cookie deletion.
    if user is not None and user.is_authenticated:
        try:
            UserHistory(userid=user.userid, action='logout').save()
        except Exception:
            log.exception('Failed to record logout in user history')

    response = HTTPFound(location='/login')
    clear_session_cookie(response, auth_settings, request=request)
    return response

@view_config(route_name='help-hotkeys', renderer='patzilla.navigator:templates/help.html')
@view_config(route_name='help-ificlaims', renderer='patzilla.navigator:templates/help.html')
def help(request):
    return {}

def favicon_view(request):
    # http://docs.pylonsproject.org/projects/pyramid/en/latest/narr/assets.html#registering-a-view-callable-to-serve-a-static-asset
    icon = resource_filename('patzilla.navigator', 'static/favicon.ico')
    if os.path.isfile(icon):
        return FileResponse(icon, request=request)
    else:
        return HTTPNotFound()

@view_config(name='portfolio-demo', renderer='patzilla.navigator:templates/portfolio-demo.mako')
def portfolio(request):
    return {}

