# -*- coding: utf-8 -*-
# (c) 2014-2022 Andreas Motl <andreas.motl@ip-tools.org>
import json
import logging
from copy import deepcopy
from email.utils import parseaddr

from bson.json_util import LEGACY_JSON_OPTIONS
from typing import Dict

from patzilla.version import __version__
from patzilla.navigator.util import dict_prefix_key
from patzilla.util.config import read_list, asbool, get_configuration


class ConfigurationError(Exception):
    pass
from patzilla.util.date import datetime_isoformat, unixtime_to_datetime
from patzilla.util.python import _exception_traceback
from patzilla.util.data.container import SmartMunch


log = logging.getLogger(__name__)


class GlobalSettings:

    def __init__(self, configfile):

        # Read configuration file.
        self.configfile = self.get_configuration_file(configfile)

        # Decode configuration settings.
        self.application_settings = self.get_application_settings()
        self.datasource_settings  = self.get_datasource_settings()
        self.vendor_settings      = self.get_vendor_settings()

        # Debugging
        #print self.datasource_settings.prettify()
        #print self.vendor_settings.prettify()

    @classmethod
    def get_configuration_file(cls, configfile=None):

        if not configfile:
            raise ValueError('Configuration file missing, either use --config=/path/to/patzilla.ini or set PATZILLA_CONFIG environment variable')

        log.info('Root configuration file:       {}'.format(configfile))
        return configfile

    def get_application_settings(self):
        """
        Read configuration file to get global settings
        """

        # TODO: Optimize: Only read once, not on each request!
        # FIXME: Maybe do the same what `attach_ops_client` does?
        #        `if '/static' in event.request.url: return`.
        settings = get_configuration(self.configfile, kind=SmartMunch)
        # Add some global settings
        settings['software_version'] = __version__

        # Amend settings: Make real Booleans from strings
        # TODO: Refactor elsewhere.
        if "smtp" in settings:
            settings['smtp']['tls'] = asbool(settings['smtp'].get('tls', True))

        return settings

    def get_datasource_settings(self, vendor=None):

        # Container for datasource settings.
        datasource_settings = SmartMunch({
            'datasources': [],
            'datasource': SmartMunch(),
            'total': SmartMunch.munchify({'fulltext_countries': [], 'details_countries': []}),
        })

        # Read datasource settings from configuration.
        datasource_settings.datasources = read_list(self.application_settings.get('ip_navigator', {}).get('datasources'))
        datasource_settings.protected_fields = read_list(self.application_settings.get('ip_navigator', {}).get('datasources_protected_fields'))

        for datasource in datasource_settings.datasources:
            datasource_info = SmartMunch()
            if vendor is None:
                settings_key = 'datasource:{name}'.format(name=datasource)
            else:
                settings_key = 'datasource:{name}:{vendor}'.format(name=datasource, vendor=vendor)

            ds_settings = self.application_settings.get(settings_key, {})
            datasource_info.setdefault('fulltext_enabled', asbool(ds_settings.get('fulltext_enabled', False)))
            datasource_info.setdefault('fulltext_countries', read_list(ds_settings.get('fulltext_countries', '')))
            datasource_info.setdefault('details_enabled', asbool(ds_settings.get('details_enabled', False)))
            datasource_info.setdefault('details_countries', read_list(ds_settings.get('details_countries', '')))
            for key, value in ds_settings.items():
                datasource_info.setdefault(key, value)

            datasource_settings.datasource[datasource] = SmartMunch.munchify(datasource_info)

            # Aggregate data for all countries.
            datasource_settings.total.fulltext_countries += datasource_info['fulltext_countries']

        return datasource_settings

    def get_vendor_settings(self):

        # Container for vendor settings
        vendor_settings = SmartMunch({
            'vendors': [],
            'vendor': SmartMunch(),
        })

        # Read vendor settings from configuration
        try:
            vendor_settings.vendors = read_list(self.application_settings.ip_navigator.vendors)
            assert vendor_settings.vendors
        except:
            log.info('No vendors configured')
            return

        for vendor in vendor_settings.vendors:

            settings_key = 'vendor:{name}'.format(name=vendor)
            if settings_key not in self.application_settings:
                raise ConfigurationError('Vendor "{vendor}" not configured in "{configfile}"'.format(
                    vendor=vendor, configfile=self.configfile))

            vendor_info = self.application_settings.get(settings_key, {})
            for key, value in vendor_info.items():
                vendor_info[key] = value

            if 'hostname_matches' in vendor_info:
                vendor_info.hostname_matches = read_list(vendor_info.hostname_matches)

            # Per-vendor email configuration.
            vendor_info.email = self.get_email_settings(vendor)

            # Per-vendor data source settings.
            vendor_info.datasource_settings = self.get_datasource_settings(vendor)

            # Collect all vendor settings.
            vendor_settings.vendor[vendor] = SmartMunch.munchify(vendor_info)

        return vendor_settings

    def get_email_settings(self, vendor):
        """
        Read default/global email settings and
        update with per-vendor email settings.
        """

        # Container for email settings
        email_settings = SmartMunch({
            'addressbook': SmartMunch(),
            'content': SmartMunch(),
        })

        for setting_name in ['addressbook', 'content']:
            setting_key = 'email_{}'.format(setting_name)
            defaults = self.application_settings.get(setting_key)
            specific = self.application_settings.get(setting_key + ':' + vendor)

            thing = deepcopy(defaults)
            if defaults and specific:
                thing.update(deepcopy(specific))

            if thing:
                for key, value in list(thing.items()):
                    thing[key] = value
                email_settings[setting_name] = thing

        return email_settings


class RuntimeSettings:
    """
    All runtime parameters in one single place, computed per request.

    - `request`: The Starlette request.
    - `settings`: The `GlobalSettings` (application, datasource, and vendor settings).
    - `user`: The requesting user.
    - `opaque`: Opaque parameters decoded from the `op` token, see `patzilla.navigator.opaquelinks`.
    """

    # TODO: Refactor IpsuiteNavigatorConfig.defaults here as well, trim down config.js

    def __init__(self, request, settings, user, opaque):

        self.request = request
        self.settings = settings
        self.user = user
        self.opaque = opaque

        self.hostname = request.headers.get('host', '').split(':')[0]
        self.development_mode = development_mode(settings.application_settings)

        self.vendor = self.effective_vendor()
        self.config = self.config_parameters()
        # Use generic defaults when no branding has been configured.
        self.theme = self.theme_parameters()

        self.beta_badge = '<span class="badge rounded-pill text-bg-success badge-large do-not-print">BETA</span>'

    def asdict(self):
        return self.__dict__.copy()

    def environment(self):
        """create default environment"""

        data = {
            'host_name': self.hostname,
            'host': self.request.headers.get('host', ''),
            'host_port': str(self.request.url.port or (443 if self.request.url.scheme == 'https' else 80)),
            'host_url': '{}://{}'.format(self.request.url.scheme, self.request.url.netloc),
            'path': self.request.url.path,
            'path_url': str(self.request.url.replace(query='')),
        }

        return data

    def config_settings(self):
        """define default settings"""

        data = {
            'app.software.version': self.settings.application_settings.software_version,
        }

        return data

    def effective_vendor(self):
        return effective_vendor(self.settings.vendor_settings, self.hostname)


    def theme_settings(self):
        """Define theme settings, using generic defaults when no vendor is configured."""

        data_source_list = [
            '<a href="https://ops.epo.org/" target="_blank" class="incognito pointer">EPO/OPS</a>',
            '<a href="https://worldwide.espacenet.com/" target="_blank" class="incognito pointer">Espacenet</a>',
            '<a href="https://depatisnet.dpma.de" target="_blank" class="incognito pointer">DPMA/DEPATISnet</a>',
            #'<a href="https://www.uspto.gov/" target="_blank" class="incognito pointer">USPTO/PATIMG</a>',
            '<a href="https://www.ic.gc.ca/eic/site/cipointernet-internetopic.nsf/eng/Home" target="_blank" class="incognito pointer">CIPO</a>',
            '<a href="https://www.ificlaims.com/" target="_blank" class="incognito pointer">IFI CLAIMS</a>',
            '<a href="https://depa.tech/" target="_blank" class="incognito pointer">MTC depa.tech</a>',
            #'<a href="https://patentfamily.com/" target="_blank" class="incognito pointer">SIP</a>',
        ]

        vendor = self.vendor or SmartMunch()

        # Compute product name variants.
        productname = vendor.get('productname') or 'PatZilla'
        productname_html = vendor.get('productname_html') or '<span class="header-logo">PatZilla <i class="circle-icon">IP</i> Navigator</span>'
        productname_login = vendor.get('productname_login') or productname_html

        # Compute bottom-right product name and version URLs.
        software_product_url = 'https://patzilla.readthedocs.io/'
        software_release_url_tpl = 'https://github.com/ip-tools/patzilla/releases/tag/{version}'
        product_link_html = \
            f'<a href="{software_product_url}" target="_blank" class="incognito pointer">{productname}</a>'
        software_version = self.settings.application_settings.software_version
        software_version_url = software_release_url_tpl.format(version=software_version)
        software_version_link_html = \
            f'<a href="{software_version_url}" target="_blank" class="incognito pointer">v{software_version}</a>'
        software_release_html = f'Release: {product_link_html} {software_version_link_html}'

        # Format email addresses
        email = vendor.get('email') or SmartMunch()
        addressbook = email.get('addressbook') or SmartMunch()
        email_support = parseaddr(addressbook.get('support') or '')[1]
        email_purchase = parseaddr(addressbook.get('purchase') or '')[1]

        data = {
            'ui.vendor.name': vendor.get('organization') or 'PatZilla',
            'ui.vendor.copyright': vendor.get('copyright_html') or '',
            'ui.productname': productname,
            'ui.productname.rich': productname_html,
            'ui.productname.html': productname_html,
            'ui.productname.login': productname_login,
            'ui.email.support': email_support,
            'ui.email.purchase': email_purchase,

            'ui.page.title': vendor.get('page_title') or 'Patent search', # + ' &nbsp; ' + self.beta_badge,
            'ui.page.subtitle': '',
            'ui.page.footer': 'Data sources: ' + ', '.join(data_source_list),
            'ui.product.release': software_release_html,
        }

        # Transfer all properties having designated prefixes 1:1
        prefixes = ['ui.', 'feature.']
        def propagate_ui_feature_settings(settings_context: Dict[str, str]):
            for key, value in settings_context.items():
                for prefix in prefixes:
                    if key.startswith(prefix):
                        if key.endswith('.enabled'):
                            value = asbool(value)
                        data[key] = value

        # Propagate global and vendor settings.
        ip_navigator = self.settings.application_settings.get('ip_navigator', {})
        propagate_ui_feature_settings(ip_navigator)
        propagate_ui_feature_settings(vendor)

        # Backward compatibility
        stylesheet = vendor.get('stylesheet_uri') or '/static/patzilla.css'
        data.setdefault('ui.stylesheet', stylesheet)

        return data

    def datasource_settings(self):
        """
        Return datasource settings while accounting for sensible settings like API URI and credentials.
        """
        datasource_settings = SmartMunch.munchify(self.settings.datasource_settings)
        if 'protected_fields' in datasource_settings:
            for fieldname in datasource_settings.protected_fields:
                for name, settings in datasource_settings.datasource.items():
                    if fieldname in settings:
                        del settings[fieldname]
            del datasource_settings['protected_fields']
        return datasource_settings

    def config_parameters(self):

        request = self.request

        # prefix environment and settings in configuration model
        environment = dict_prefix_key(self.environment(), 'request.')
        setting_params = dict_prefix_key(self.config_settings(), 'setting.')
        request_params = dict(request.query_params)
        user = self.user
        user_params = {}
        if user:

            # Formulate JS-domain settings
            user_params = dict_prefix_key({
                'modules': user.modules,
                'tags': user.tags},
                'user.')

            # Get representation of user attributes
            user_dict = json.loads(user.to_json(json_options=LEGACY_JSON_OPTIONS))

            # Strip sensitive information
            for sensitive_field in ('_id', 'password', 'upstream_credentials', 'billing'):
                user_dict.pop(sensitive_field, None)

            # Add whole user attributes to JS-domain
            user_params['user'] = user_dict

        request_opaque = dict(self.opaque.data)
        request_opaque_meta = dict_prefix_key(dict(self.opaque.meta), 'opaque.meta.')

        try:
            unixtime = self.opaque.meta.get('exp')
            if unixtime:
                request_opaque['link_expires'] = datetime_isoformat(unixtime_to_datetime(int(unixtime)))
        except Exception as ex:
            log.error(
                'Could not compute opaque parameter link expiry time, unixtime=%s. '
                'Exception was: %s\n%s', unixtime, ex, _exception_traceback())

        # A. parameter firewall, INPUT

        # determine if we're in view-only mode by matching against the hostname
        host = request.headers.get('host', '')
        isviewer = 'patentview' in host or 'viewer' in host or 'patview' in host

        # 1. don't allow "query" from outside on view-only domains
        if 'query' in request_params and isviewer:
            log.warning('Parameter "query=%s" not allowed on host "%s", purging it', request_params['query'], host)
            del request_params['query']


        # B. merge parameters
        # 1. use "environment" as foundation (prefixed "request.")
        # 2. merge "settings" (prefixed "setting.")
        # 3. merge "opaque meta" parameters (prefixed "opaque.meta.")
        # 4. merge "request parameters"
        # 5. merge "user parameters"
        # 6. merge "opaque parameters" taking the highest precedence
        params = {}
        params['system'] = self.datasource_settings()
        params.update(environment)
        params.update(setting_params)
        params.update(request_opaque_meta)
        params.update(request_params)
        params.update(user_params)
        params.update(request_opaque)


        # C. parameter firewall, OUTPUT

        # remove "opaque parameter"
        if 'op' in params:
            del params['op']


        # D. special customizations

        # 0. Vendor
        params['vendor'] = self.vendor.get("name")

        # 1. On patentview domains, limit access to liveview mode only
        params['isviewer'] = isviewer
        if isviewer:
            params['mode'] = 'liveview'

        # 2. Compute whether data sources are enabled
        params['datasources_enabled'] = []
        for datasource in self.settings.datasource_settings.datasources:
            if self.is_datasource_enabled(datasource):
                params['datasources_enabled'].append(datasource)

        # E. backward-compat amendments
        for key, value in params.items():
            if key.startswith('ship_'):
                newkey = key.replace('ship_', 'ship-')
                params[newkey] = value
                del params[key]

        return params

    def is_datasource_enabled(self, datasource):

        # Default data sources are always enabled
        if datasource in ['ops', 'depatisnet']:
            return True

        # Compatibility aliasing
        datasource_user_module = datasource
        if datasource == 'ificlaims':
            datasource_user_module = 'ifi'

        # Debugging: Emulate specific conditions
        #self.development_mode = False

        # Matching
        enabled = \
            datasource in self.settings.datasource_settings.datasources and \
            (self.development_mode or \
             datasource in self.user.modules or \
             datasource_user_module in self.user.modules)

        return enabled

    def theme_parameters(self):
        request = self.request

        params = self.theme_settings()

        # 3. add badges for staging- and development-environments
        badge_text = None
        label_kind = None
        if 'localhost' in self.hostname or '127.0.0.' in self.hostname:
            badge_text = 'localhost'
            label_kind = 'info'
        elif 'develop' in self.hostname:
            badge_text = 'development'
            label_kind = 'info'
        elif 'staging' in self.hostname:
            badge_text = 'staging'
            label_kind = 'info'

        if badge_text and label_kind:
            params['ui.environment.badge'] = \
                '<span class="badge rounded-pill text-bg-{label_kind} badge-large do-not-print">{badge_text}</span>'.format(**locals())

        # TODO: Move the html stuff elsewhere!
        if self.config.get('mode') == 'liveview':
            params['ui.page.title'] = 'Patent view'
            params['ui.spinner'] = ' &nbsp; <i class="spinner icon-refresh icon-spin" style="display: none"></i>'
            if self.config.get('datasource') == 'review':
                params['ui.page.statusline'] =\
                '<span id="ui-project-name"></span>' +\
                ' <span id="ui-project-dates"></span>'

            link_expires = self.config.get('link_expires')
            if link_expires:
                params.setdefault('ui.page.statusline', '')
                params['ui.page.statusline'] += ' <span id="ui-opaquelink-expiry"></span>'

        return params


def effective_vendor(vendor_settings, hostname):
    """
    The selection process will use the first configured vendor as default,
    after that it will search through the other configured vendors and will
    select the one which matches the "hostname_matches" pattern
    on a first come, first serve basis.
    """

    # Skip resolving effective vendor when no vendors are configured at all
    if vendor_settings is None or not vendor_settings.vendors:
        return SmartMunch()

    # Select vendor by matching hostnames
    vendor_names = vendor_settings.vendors
    for vendor_name in vendor_names:
        vendor_info = vendor_settings.vendor[vendor_name]
        vendor_info['name'] = vendor_name
        if 'hostname_matches' in vendor_info:
            for hostname_candidate in vendor_info.hostname_matches:
                if hostname_candidate in hostname:
                    return vendor_info

    # If no vendor can be resolved, use first configured vendor as fallback
    vendor_name = vendor_settings.vendors[0]
    vendor_info = vendor_settings.vendor[vendor_name]

    return vendor_info


class JavascriptParameterFiddler:

    def __init__(self, name, runtime_settings):
        self.name = name
        self.runtime_settings = runtime_settings

    def render(self):
        """
        Transfer runtime settings to Javascript
        """

        # Serialize parameters to json
        # Merge hidden request parameters, e.g. "database=" gets stripped away from site.mako to avoid referrer spam
        # Push current configuration state to browser history
        tplvars = self.runtime_settings.asdict()
        tplvars['config'] = json.dumps(tplvars['config'])
        tplvars['theme']  = json.dumps(tplvars['theme'])
        javascript_config = 'var navigator_configuration = {config};'.format(**tplvars)
        javascript_theme  = 'var navigator_theme = {theme};'.format(**tplvars)
        payload = '\n'.join([javascript_config, javascript_theme])
        return payload


# Whether we are in development or production mode
def development_mode(application_settings):
    try:
        return asbool(application_settings.ip_navigator.development_mode)
    except:
        return False
