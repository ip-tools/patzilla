# -*- coding: utf-8 -*-
# (c) 2026 Andreas Motl <andreas.motl@ip-tools.org>
"""
Manage USPTO Open Data Portal clients and credentials.
"""
import hashlib
import logging
import os

from starlette.exceptions import HTTPException

from patzilla.access.generic.credentials import AbstractCredentialsGetter
from patzilla.access.uspto.client import UsptoOpendataClient

logger = logging.getLogger(__name__)

__all__ = [
    "UsptoOpendataClientPool",
    "UsptoOpendataCredentialsGetter",
    "create_pool",
]


def create_pool(datasource_settings):
    """
    Create an ODP client pool when the adapter is configured.

    The pool is created even when no system-wide API key is available, so
    per-user credentials can still be used. When no credentials can be
    discovered during a request, ``resolve_client`` returns ``None`` and the
    data source is skipped gracefully.
    """
    settings = datasource_settings.datasource.get("uspto", {}) if datasource_settings else {}
    api_key = settings.get("api_key") or os.environ.get("USPTO_API_KEY")
    base_url = settings.get("api_uri") or os.environ.get("USPTO_PATENT_DATA_BASE_URL")

    if not api_key:
        logger.info("USPTO ODP adapter has no system-wide API key, per-user credentials may still be used")

    return UsptoOpendataClientPool(api_key=api_key, base_url=base_url)


class UsptoOpendataCredentialsGetter(AbstractCredentialsGetter):
    """Discover USPTO ODP credentials from settings or environment variables."""

    @staticmethod
    def from_settings(datasource_settings):
        """Read the API key from datasource settings."""
        datasource = datasource_settings.datasource
        settings = datasource.get("uspto", {})
        api_key = settings.get("api_key")
        if not api_key:
            raise KeyError("No USPTO API key configured")
        return {"api_key": api_key}

    @staticmethod
    def from_environment():
        """Read the API key from the ``USPTO_API_KEY`` environment variable."""
        api_key = os.environ.get("USPTO_API_KEY")
        if not api_key:
            raise KeyError("USPTO_API_KEY is not set")
        return {"api_key": api_key}


class UsptoOpendataClientPool:
    """USPTO ODP client pool, holding one client per credentials context."""

    def __init__(self, api_key=None, base_url=None):
        """Initialize the pool with optional fallback settings."""
        logger.info("Creating upstream client pool for USPTO ODP")
        self.api_key = api_key
        self.base_url = base_url
        self.clients = {}

    def get(self, identifier, credentials=None):
        """Return a client for a credentials context, creating it on first use."""
        cache_key = self._cache_key(identifier, credentials)
        if cache_key not in self.clients:
            if credentials is None:
                raise HTTPException(401, "Unable to discover credentials for USPTO ODP. identifier={}".format(identifier))
            logger.info("Creating upstream client for USPTO ODP. identifier={}".format(identifier))
            self.clients[cache_key] = UsptoOpendataClient(
                api_key=credentials["api_key"],
                base_url=self.base_url,
            )
        return self.clients.get(cache_key)

    @staticmethod
    def _cache_key(identifier, credentials):
        """Build a client cache key that isolates different credentials."""
        api_key = (credentials or {}).get("api_key") or ""
        fingerprint = hashlib.sha256(api_key.encode("utf-8")).hexdigest()
        return identifier, fingerprint
