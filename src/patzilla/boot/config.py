# -*- coding: utf-8 -*-
# (c) 2014-2026 Andreas Motl <andreas.motl@ip-tools.org>
import os
import tempfile
import typing as t
from copy import copy

# Built-in defaults for running PatZilla without a configuration file.
DEFAULT_DATASOURCES = ("ops", "depatisnet")

# Environment variables for essential application settings, mapped to their
# corresponding `[app:main]` keys.
ENVIRONMENT_SETTINGS = {
    "PATZILLA_DATABASE_URI": "mongodb.patzilla.uri",
    "PATZILLA_CACHE_URI": "cache.url",
}


def environment_application_settings(environ: t.Optional[t.Mapping[str, str]] = None) -> t.Dict[str, str]:
    """
    Return application settings supplied through environment variables.

    Only non-empty variables are returned, so absent or empty values keep the
    configured or built-in defaults.
    """
    environ = os.environ if environ is None else environ
    return {
        setting: environ[variable]
        for variable, setting in ENVIRONMENT_SETTINGS.items()
        if environ.get(variable)
    }


class BootConfiguration:
    """
    Provide configuration file snippets to the application bootloader.
    It is needed when configuring the application at runtime.
    """

    # A minimal snippet for configuring PatZilla.
    INI_APPLICATION = """
# PatZilla application configuration
#
# For a full variant, see:
# https://github.com/ip-tools/patzilla/blob/main/src/patzilla/config/development.ini.tpl

[app:main]
flavor = {flavor}

[ip_navigator]
datasources = {datasources}
    """.strip()

    # The full snippet for configuring the logging subsystem.
    INI_LOGGING = """
# Logging configuration
# See also: https://docs.python.org/3/library/logging.config.html#configuration-file-format

[loggers]
keys = root, oauthlib, sqlalchemy, patzilla

[handlers]
keys = console

[formatters]
keys = generic

[logger_root]
level = INFO
handlers = console

[logger_oauthlib]
level = INFO
handlers =
qualname = oauthlib

[logger_sqlalchemy]
level = INFO
handlers =
qualname = sqlalchemy.engine
# "level = INFO" logs SQL queries.
# "level = DEBUG" logs SQL queries and results.
# "level = WARN" logs neither.  (Recommended for production systems.)

[logger_patzilla]
level = INFO
handlers =
qualname = patzilla


[handler_console]
class = StreamHandler
args = (sys.stderr,)
level = NOTSET
formatter = generic

[formatter_generic]
format = %(asctime)s %(levelname)-8.8s [%(name)-40s] %(message)s
    """.strip()

    def __init__(self, flavor=None, datasources=None):
        self.flavor = flavor or "minimal"
        self.datasources = list(DEFAULT_DATASOURCES if datasources is None else datasources)
        self._tmpfiles = []

    @property
    def for_logger(self):
        return self.tmpfile(self.INI_LOGGING, suffix=".ini")

    @property
    def for_application(self):
        application_ini = copy(self.INI_APPLICATION)
        application_ini = application_ini.format(flavor=self.flavor, datasources=", ".join(self.datasources))
        return self.tmpfile(application_ini, suffix=".ini")

    def tmpfile(self, payload, suffix=None):
        """
        Create a temporary file with given content.
        """
        tmp = tempfile.NamedTemporaryFile(mode='w+', suffix=suffix)
        self._tmpfiles.append(tmp)
        tmp.write(payload)
        tmp.flush()
        tmp.seek(0)
        return tmp.name
