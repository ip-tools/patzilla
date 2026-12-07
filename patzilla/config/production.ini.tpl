# ===============================================
# PatZilla application configuration (production)
# ===============================================

[main]
include     = vendors.ini


[ip_navigator]

# Which vendors are enabled?
# The selection process will use the first configured vendor as default, after that it
# will search through the other configured vendors and will select the one which matches
# the "hostname_matches" pattern on a first come, first serve basis.
vendors     = patzilla

# Which datasources are configured?
# Choose one or more of ops, depatisnet, depatisconnect, ificlaims, depatech, sip, uspto.
datasources = ops, depatisnet, espacenet

# Fields to protect from being leaked into Javascript environment
datasources_protected_fields = api_consumer_key, api_consumer_secret, api_key, api_uri, api_username, api_password

# Whether to run the instance in development mode.
# Keep this disabled for installations from PyPI or Docker, because development
# mode expects unminified JavaScript assets which are not included in the package.
development_mode    = false


# ====================
# Vendor configuration
# ====================

[vendor:patzilla]
organization        = PatZilla
productname         = PatZilla IP Navigator
productname_html    = <span class="header-logo">PatZilla <i class="circle-icon">IP</i> Navigator</span>
page_title          = Patent search
copyright_html      = &copy; 2013-2026, <a href="https://patzilla.readthedocs.io/" class="incognito pointer" target="_blank">The PatZilla Developers</a> — All rights reserved.
stylesheet_uri      = /static/patzilla.css


# ========================
# Datasource configuration
# ========================

[datasource:ops]

# Application-wide authentication credentials
api_consumer_key    = {ops_api_consumer_key}
api_consumer_secret = {ops_api_consumer_secret}

# Q: What is the coverage for full-text descriptions and claims in OPS?
# A: OPS currently supplies descriptions and claims for documents published by the following authorities:
#    EP, WO, AT, BE, BG, CA, CH, CY, CZ, DK, EE, ES, FR, GB, GR, HR, IE, IT, LT, LU, MC, MD, ME, NO, PL, PT, RO, RS, SE, SK
#    - https://www.epo.org/searching-for-patents/data/web-services/ops/faq.html#faq-74
#    - https://www.epo.org/searching-for-patents/technical/full-text-additions.html
#    - https://forums.epo.org/ops-extends-data-coverage-for-character-coded-full-text-xml-to-19-country-collections-7833
fulltext_enabled = true
fulltext_countries = EP, WO, AT, BE, BG, CA, CH, CY, CZ, DK, EE, ES, FR, GB, GR, HR, IE, IT, LT, LU, MC, MD, ME, NO, PL, PT, RO, RS, SE, SK


[datasource:espacenet]

fulltext_enabled = true
fulltext_countries = DE, US


[datasource:depatisconnect]

# Local development
#api_uri = http://localhost:20300

# Production
api_uri = {depatisconnect_api_uri}

# 2014-07-02: Add fulltexts for DE and US through DEPATISconnect
fulltext_enabled = true
fulltext_countries = DE, US


[datasource:ificlaims]

# API connection settings
api_uri      = {ificlaims_api_uri}
api_uri_json = {ificlaims_api_uri_json}
api_username = {ificlaims_api_username}
api_password = {ificlaims_api_password}

# 2017-03-09: Add fulltexts for more countries through IFI CLAIMS
fulltext_enabled = true
fulltext_countries = BE, CA, CN, FR, GB, IN, JP, KR, LU, NL, RU
# Not enabled yet: EA, SI, ES, IN, AU, HK, BR, PL, CZ, IT, NZ, HU, TR, DK, HR, YU, RS, PT, UA, ZA, SE, MX, NO, BG, SK, TW, AR, GR, ID, IL, FI, DD, CS, MC

details_enabled = true
details_countries = CN, IN, KR


[datasource:depatech]

# API connection settings
api_uri      = {depatech_api_uri}
api_username = {depatech_api_username}
api_password = {depatech_api_password}


[datasource:uspto]

# API connection settings for the USPTO Open Data Portal.
# https://data.uspto.gov/apikey
api_key = {uspto_api_key}
#api_uri = https://api.uspto.gov


# ========================
# Authentication settings
# ========================

[auth]

# Passwordless email magic-link authentication
# Disabled until `public_base_url` below is configured, sign-in links cannot be sent otherwise.
# Single-use links, valid for 15 minutes
magic_link_enabled                   = false
magic_link_allow_signup              = true
magic_link_ttl_seconds               = 900
# Rate limits, counted per window of 15 minutes
magic_link_rate_limit_count          = 5
magic_link_rate_limit_window_seconds = 900
magic_link_default_tags              = self-registered
magic_link_default_modules           =

# Server-side session & cookie settings
# Session lifetime: 14 days, renewed when less than 7 days remain
session_ttl_seconds                  = 1209600
session_renewal_threshold_seconds    = 604800
session_cookie_name                  = patzilla_session
session_cookie_secure                = true
session_cookie_samesite              = Lax

# Respond to unauthenticated page requests with an HTTP Basic challenge
# instead of the login form.
basic_auth_enabled                   = false

# Public base URL for links sent via email, required for magic-link authentication (e.g. https://patzilla.example.org)
public_base_url                      =

# Reverse proxies whose X-User-Id and X-Forwarded-For headers are trusted, comma separated
# IP addresses, e.g. the address of nginx-auth (see nginx-auth/etc/nginx.conf). When the
# application is reached through the bundled local nginx-auth, this is 127.0.0.1.
trusted_proxies                      = 127.0.0.1

# Never log magic links in production
log_magic_link_in_dev                = false



# ========================
# Email/SMTP configuration
# ========================

[smtp]
# smtp host information
# Port: smtp submission port, default: 25
# TLS: use TLS, default: true
hostname = {smtp_hostname}
port     = 587
tls      = true
username = {smtp_username}
password = {smtp_password}

[email_addressbook]

# Sender addresses "From" and "Reply-To"
from        = PatZilla IP Navigator <navigator-system@example.org>
reply       = PatZilla IP Navigator Support <navigator-support@example.org>

# Recipient addresses "To:"
support     = PatZilla IP Navigator Support <navigator-support@example.org>
system      = PatZilla IP Navigator System <navigator-system@example.org>
purchase    = PatZilla IP Navigator Sales <navigator-sales@example.org>


[email_content]

# Email content defaults
subject_prefix = [PatZilla]
body =
    Sehr geehrter Kunde,
    \n
    vielen Dank für Ihre Nachricht!
    \n
    Diese E-Mail wurde aufgrund Ihrer Mitteilung automatisch von unserem Trackingsystem generiert,
    wir werden Ihre Anfrage so schnell wie möglich beantworten.
    \n
    Bitte kommen Sie sonst telefonisch auf uns zu, unsere Telefonnummer finden Sie in der E-Mail Signatur.
    \n
    Mit freundlichen Grüßen,
    Ihr PatZilla IP Navigator Support Team.
    \n
    ----
    \n
    Message:
    {{ message }}
    \n

    {% if details: %}
    Details: {{ details }}
    \n
    {% endif %}

    {% if filenames: %}
    Im Anhang finden Sie weitere technische Details zu Ihrer Anfrage aus dem Systemkontext:
    {{ filenames }}
    \n
    {% endif %}

signature =
    ACME Inc.
    Way 42
    12345 Universe

    Email: info@example.org
    Web: https://example.org



###
# Reverse proxy configuration
###

# Evaluate `X-Forwarded-Proto` and `X-Forwarded-For` headers set by a reverse proxy.
# Only enable this when the application is exclusively reachable through the reverse proxy.
[proxy]
trusted_hosts = *

# Serve the application below a path prefix, e.g. `/patzilla`.
#root_path = /patzilla



###
# Web application configuration
###

[app:main]

# Whether to reload Mako templates when they change.
reload_templates = false

# Whether to publish the OpenAPI schema and documentation at `/api/openapi.json` and `/api/docs`.
# Beware: Some endpoints are only protected by the reverse proxy.
api.docs = false

# Database configuration
mongodb.patzilla.uri = mongodb://localhost:27017/patzilla


# Cache settings
cache.url = mongodb://localhost:27017/beaker.cache
cache.regions = search, medium, longer, static
cache.key_length = 512

cache.search.type = ext:mongodb
cache.search.sparse_collection = true

cache.medium.type = mongodb_gridfs
cache.medium.sparse_collection = true
cache.longer.type = mongodb_gridfs
cache.longer.sparse_collection = true
cache.static.type = mongodb_gridfs
cache.static.sparse_collection = true

# 1 hour
#cache.search.expire = 3600
# 2 hours
cache.search.expire = 7200
# 6 hours
#cache.search.expire = 21600

# medium: 1 day
cache.medium.expire = 86400

# longer: 1 week
cache.longer.expire = 604800

# static: 1 month
cache.static.expire = 2592000



###
# HTTP server configuration, used by `patzilla serve`
###

[server:main]
host = 0.0.0.0
port = 6543
# Number of worker threads for processing requests. Default: 40.
#threads = 40

###
# logging configuration
# https://docs.python.org/3/library/logging.config.html#configuration-file-format
###

[loggers]
keys = root, oauthlib, sqlalchemy, patzilla

[handlers]
keys = console

[formatters]
keys = generic

[logger_root]
level = INFO
handlers = console

[logger_patzilla]
level = INFO
handlers =
qualname = patzilla

[logger_oauthlib]
level = WARN
handlers =
qualname = oauthlib

[logger_sqlalchemy]
level = WARN
handlers =
qualname = sqlalchemy.engine
# "level = INFO" logs SQL queries.
# "level = DEBUG" logs SQL queries and results.
# "level = WARN" logs neither.  (Recommended for production systems.)


[handler_console]
class = StreamHandler
args = (sys.stderr,)
level = NOTSET
formatter = generic

[formatter_generic]
format = %(asctime)s %(levelname)-8.8s [%(name)-40s][%(threadName)s] %(message)s
