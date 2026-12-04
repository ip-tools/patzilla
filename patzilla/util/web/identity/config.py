# -*- coding: utf-8 -*-
# (c) 2026 Andreas Motl <andreas.motl@ip-tools.org>
"""
Typed configuration settings for authentication (magic links and sessions).
"""
from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any, Mapping, Optional
from urllib.parse import urlsplit

from patzilla.util.config import asbool, read_list

log = logging.getLogger(__name__)


DEFAULT_MAGIC_LINK_TTL_SECONDS = 900  # 15 minutes
DEFAULT_MAGIC_LINK_RATE_LIMIT_COUNT = 5
DEFAULT_MAGIC_LINK_RATE_LIMIT_WINDOW_SECONDS = 180  # 3 minutes
DEFAULT_SESSION_TTL_SECONDS = 14 * 24 * 60 * 60  # 14 days
DEFAULT_SESSION_RENEWAL_THRESHOLD_SECONDS = 7 * 24 * 60 * 60  # 7 days

# Cookie of the former nginx-auth login. It is no longer accepted, only expired
# during sign-in/sign-out so browsers drop it.
LEGACY_AUTH_COOKIE_NAME = "Auth"


def is_valid_public_base_url(url: str) -> bool:
    """Check that emailed links can use this absolute HTTP(S) URL, with an optional path prefix."""
    # Reject even empty query and fragment components, which urlsplit reports as empty strings.
    # chr(DEL) == 127, e.g. https://exa\x7fmple.org
    if any(char in url for char in "?#\\") or any(char.isspace() or ord(char) < 32 or ord(char) == 127 for char in url):
        return False
    try:
        parts = urlsplit(url)
        port = parts.port
        return (
            parts.scheme in ("http", "https")
            and bool(parts.hostname)
            and parts.username is None
            and (port is None or port > 0)
        )
    except ValueError:
        return False


@dataclass(frozen=True)
class AuthSettings:
    """
    Configuration container for the `[auth]` INI section.
    """

    magic_link_enabled: bool = False
    magic_link_allow_signup: bool = True
    magic_link_ttl_seconds: int = DEFAULT_MAGIC_LINK_TTL_SECONDS
    magic_link_rate_limit_count: int = DEFAULT_MAGIC_LINK_RATE_LIMIT_COUNT
    magic_link_rate_limit_window_seconds: int = DEFAULT_MAGIC_LINK_RATE_LIMIT_WINDOW_SECONDS
    magic_link_default_tags: tuple[str, ...] = ("self-registered",)
    magic_link_default_modules: tuple[str, ...] = ()

    session_ttl_seconds: int = DEFAULT_SESSION_TTL_SECONDS
    session_renewal_threshold_seconds: int = DEFAULT_SESSION_RENEWAL_THRESHOLD_SECONDS
    session_cookie_name: str = "patzilla_session"
    session_cookie_secure: bool = False
    session_cookie_samesite: str = "Lax"

    public_base_url: str = ""
    trusted_proxies: tuple[str, ...] = ()
    log_magic_link_in_dev: bool = True

    @classmethod
    def from_mapping(cls, data: Optional[Mapping[str, Any]]) -> AuthSettings:
        """
        Parse an `[auth]` settings mapping into a typed `AuthSettings` instance.
        """
        raw = data or {}

        default_tags = tuple(read_list(raw.get("magic_link_default_tags", "self-registered")))
        default_modules = tuple(read_list(raw.get("magic_link_default_modules", "")))

        samesite = str(raw.get("session_cookie_samesite", "Lax")).strip() or "Lax"
        if samesite not in {"Strict", "Lax", "None"}:
            samesite = "Lax"

        secure = asbool(raw.get("session_cookie_secure", False))
        if samesite == "None" and not secure:
            # Browsers discard SameSite=None cookies without the Secure attribute.
            raise ValueError("session_cookie_samesite=None requires session_cookie_secure=true")

        session_ttl_seconds = max(60, int(raw.get("session_ttl_seconds", DEFAULT_SESSION_TTL_SECONDS)))
        if "session_renewal_threshold_seconds" in raw:
            renewal_threshold = max(0, int(raw["session_renewal_threshold_seconds"]))
            # Zero disables renewal. Otherwise the threshold must lie strictly below the lifetime, or a fresh
            # session would qualify for renewal on every request.
            if renewal_threshold and renewal_threshold >= session_ttl_seconds:
                raise ValueError("session_renewal_threshold_seconds must be below session_ttl_seconds")
        else:
            # Derive the default from the effective lifetime, otherwise every request would renew a fresh session.
            renewal_threshold = min(DEFAULT_SESSION_RENEWAL_THRESHOLD_SECONDS, session_ttl_seconds // 2)

        public_base_url = str(raw.get("public_base_url", "")).strip().rstrip("/")

        # Magic-link sign-in stays off until its public URL is configured, links cannot be sent otherwise.
        magic_link_enabled = asbool(raw.get("magic_link_enabled", False))
        if magic_link_enabled and not is_valid_public_base_url(public_base_url):
            log.warning("[auth] magic_link_enabled requires a valid public_base_url, magic-link sign-in stays disabled")
            magic_link_enabled = False

        return cls(
            magic_link_enabled=magic_link_enabled,
            magic_link_allow_signup=asbool(raw.get("magic_link_allow_signup", True)),
            magic_link_ttl_seconds=max(
                60, int(raw.get("magic_link_ttl_seconds", DEFAULT_MAGIC_LINK_TTL_SECONDS))
            ),
            magic_link_rate_limit_count=max(
                1, int(raw.get("magic_link_rate_limit_count", DEFAULT_MAGIC_LINK_RATE_LIMIT_COUNT))
            ),
            magic_link_rate_limit_window_seconds=max(
                60,
                int(
                    raw.get(
                        "magic_link_rate_limit_window_seconds",
                        DEFAULT_MAGIC_LINK_RATE_LIMIT_WINDOW_SECONDS,
                    )
                ),
            ),
            magic_link_default_tags=default_tags,
            magic_link_default_modules=default_modules,
            session_ttl_seconds=session_ttl_seconds,
            session_renewal_threshold_seconds=renewal_threshold,
            session_cookie_name=str(raw.get("session_cookie_name", "patzilla_session")).strip()
            or "patzilla_session",
            session_cookie_secure=secure,
            session_cookie_samesite=samesite,
            public_base_url=public_base_url,
            trusted_proxies=tuple(read_list(raw.get("trusted_proxies", ""))),
            log_magic_link_in_dev=asbool(raw.get("log_magic_link_in_dev", True)),
        )

    @classmethod
    def from_registry(cls, registry: Any) -> AuthSettings:
        """
        Extract `[auth]` settings from a Pyramid application registry.
        """
        app_settings = getattr(registry, "application_settings", None)
        if isinstance(app_settings, Mapping) and "auth" in app_settings:
            return cls.from_mapping(app_settings.get("auth"))

        pyramid_settings = getattr(registry, "settings", None)
        if isinstance(pyramid_settings, Mapping):
            auth_prefixed = {
                key.removeprefix("auth."): value
                for key, value in pyramid_settings.items()
                if isinstance(key, str) and key.startswith("auth.")
            }
            if auth_prefixed:
                return cls.from_mapping(auth_prefixed)

        return cls()
