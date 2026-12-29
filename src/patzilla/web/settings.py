# -*- coding: utf-8 -*-
# (c) 2026 Andreas Motl <andreas.motl@ip-tools.org>
"""
Web application settings, read from the `[app:main]`, `[proxy]`, and `[server:main]`
sections of the INI file.
"""
import os
import typing as t
from configparser import ConfigParser, InterpolationError
from pathlib import Path

from pydantic import BaseModel, Field

from patzilla.boot.config import environment_application_settings
from patzilla.util.config import asbool


class ProxySettings(BaseModel):
    # Trust `X-Forwarded-*` headers from these hosts, and serve below this path prefix.
    trusted_hosts: str = "*"
    root_path: str = ""


class ServerSettings(BaseModel):
    host: str = "127.0.0.1"
    port: int = 6543
    threads: t.Optional[int] = None


class WebSettings(BaseModel):
    configfile: t.Optional[Path] = None
    flavor: t.Literal["web", "minimal"] = "web"
    mongodb_uri: t.Optional[str] = None
    reload_templates: bool = False
    api_docs: bool = False
    proxy: t.Optional[ProxySettings] = None
    server: ServerSettings = Field(default_factory=ServerSettings)
    # All `[app:main]` settings, e.g. `cache.*`.
    app: t.Dict[str, str] = Field(default_factory=dict)
    has_logging: bool = False

    @classmethod
    def from_ini(cls, path: t.Union[str, Path]) -> "WebSettings":
        path = Path(path).absolute()
        if not path.exists():
            raise FileNotFoundError(f"Configuration file not found: {path}")
        parser = ConfigParser(defaults={"here": str(path.parent), "__file__": str(path)})
        parser.optionxform = str  # ty: ignore[invalid-assignment]
        parser.read(path)

        app = _section(parser, "app:main")
        app.update(environment_application_settings())
        flavor = app.pop("flavor", "web")

        proxy_options = _section(parser, "proxy")
        if proxy_options:
            proxy_options["root_path"] = proxy_options.get("root_path", "").rstrip("/")
            proxy = ProxySettings(**proxy_options)
        else:
            proxy = None

        server = _section(parser, "server:main")

        return cls(
            configfile=path,
            flavor=flavor,  # ty: ignore[invalid-argument-type]
            mongodb_uri=app.get("mongodb.patzilla.uri"),
            reload_templates=asbool(app.get("reload_templates")),
            api_docs=asbool(app.get("api.docs")),
            proxy=proxy,
            server=ServerSettings(**server),
            app=app,
            has_logging=parser.has_section("loggers"),
        )

    @classmethod
    def from_environment(cls) -> "WebSettings":
        """
        Read settings from `PATZILLA_CONFIG`, or use built-in defaults when it is not set.

        Essential application settings can be supplied using environment
        variables, see `patzilla.boot.config.ENVIRONMENT_SETTINGS`.
        """
        configfile = os.environ.get("PATZILLA_CONFIG")
        if configfile:
            return cls.from_ini(configfile)

        app = environment_application_settings()
        return cls(
            mongodb_uri=app.get("mongodb.patzilla.uri"),
            app=app,
        )


def _section(parser: ConfigParser, name: str) -> t.Dict[str, str]:
    """Read a section, resolving `%(here)s` interpolation, using raw values otherwise."""
    if not parser.has_section(name):
        return {}
    result = {}
    for key in parser.options(name):
        if key in ("here", "__file__"):
            continue
        try:
            result[key] = parser.get(name, key)
        except InterpolationError:
            result[key] = parser.get(name, key, raw=True)
    return result
