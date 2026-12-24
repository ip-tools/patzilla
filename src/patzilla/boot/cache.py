# -*- coding: utf-8 -*-
# (c) 2022 Andreas Motl <andreas.motl@ip-tools.org>
from __future__ import absolute_import
import functools
import logging
import os
import shutil
from hashlib import sha1
from itertools import chain
from typing import Dict, Union

import platformdirs
from beaker.cache import Cache, CacheManager, bindfuncargs, cache_regions
from beaker.exceptions import BeakerException
from beaker.util import (
    DEFAULT_CACHE_KEY_LENGTH, coerce_cache_params, func_namespace, func_signature,
    parse_cache_config_options,
)

from patzilla.boot.config import environment_application_settings

logger = logging.getLogger(__name__)


def get_cache_directory(testing=False):
    appname = "patzilla"
    if testing:
        appname += "-testing"
    cache_directory = os.path.join(platformdirs.user_cache_dir(appname=appname), "cache")
    os.makedirs(cache_directory, exist_ok=True)
    return cache_directory


def configure_cache_backend(kind="memory", cache_directory=None, clear_cache=False):
    """
    Configure and bootstrap the Beaker cache backend adapter.

    Currently, it supports "memory", "filesystem" and "mongodb".
    """

    cache_opts: Dict[str, Union[str, bool, int]]
    cache_location = None

    # Cache backend: memory.
    if kind == "memory":
        cache_opts = {
            'cache.type': 'memory',
        }

    # Cache backend: filesystem.
    elif kind == "filesystem":

        if cache_directory is None:
            cache_directory = get_cache_directory()

        if clear_cache:
            shutil.rmtree(cache_directory)

        cache_data_dir = os.path.join(cache_directory, "data")
        cache_lock_dir = os.path.join(cache_directory, "lock")
        cache_opts = {
            'cache.type': 'file',
            'cache.data_dir': cache_data_dir,
            'cache.lock_dir': cache_lock_dir,
        }

        cache_location = cache_directory

    elif kind == "mongodb":
        cache_opts = {
            'cache.type': 'ext:mongodb',
            'cache.url': 'mongodb://localhost:27017/beaker.cache',
            'cache.sparse_collection': True,
        }

    else:
        raise TypeError("Unknown cache backend: {}".format(kind))

    # Set general options.
    cache_opts.update({
        'cache.regions': 'static,search,medium,longer',
        'cache.search.expire': 7200,     # 120 minutes
        'cache.medium.expire': 86400,    # 1 day
        'cache.longer.expire': 604800,   # 1 week
        'cache.static.expire': 2592000,  # 1 month
        'cache.key_length': 512,
    })

    # Configure the caching subsystem at runtime.
    logger.info("Configuring object cache. kind={}, location={}".format(kind, cache_location))
    CacheManager(**parse_cache_config_options(cache_opts))


def configure_cache_regions(settings):
    """
    Configure Beaker cache regions from application settings with `cache.` prefix,
    e.g. `cache.regions = search, static` and `cache.search.expire = 7200`.

    When no cache is configured, establish a local filesystem cache in the
    user's cache directory. A MongoDB cache URI selects MongoDB backends
    automatically. This is the same procedure `pyramid_beaker` used before,
    with built-in defaults for running without a configuration file.
    """
    cache_settings = {"regions": []}

    def apply_settings(source):
        """Map `cache.*` and `beaker.cache.*` keys into Beaker settings."""
        for key, value in source.items():
            for prefix in ("beaker.cache.", "cache."):
                if key.startswith(prefix):
                    name = key[len(prefix):].strip()
                    cache_settings[name] = value.strip() if isinstance(value, str) else value

    apply_settings(settings)
    environment_settings = environment_application_settings()
    apply_settings(environment_settings)
    environment_cache_url = environment_settings.get("cache.url")

    # Baseline defaults for regions, expiration, and key length.
    if not cache_settings.get("regions"):
        cache_settings["regions"] = ["static", "search", "medium", "longer"]
    if "expire" not in cache_settings:
        for region, expire in (
            ("search", 7200),
            ("medium", 86400),
            ("longer", 604800),
            ("static", 2592000),
        ):
            cache_settings.setdefault("%s.expire" % region, expire)
    cache_settings.setdefault("key_length", 512)
    cache_settings.setdefault("enabled", True)

    # A recognized cache URI selects default backends. Environment overrides
    # apply the selected backend to all explicit region types as well.
    url = cache_settings.get("url")
    if isinstance(url, str) and url.startswith(("mongodb://", "mongodb+srv://")):
        # Use the document backend for search caches and GridFS for
        # binary attachments, matching the production blueprint.
        if environment_cache_url:
            cache_settings["type"] = "ext:mongodb"
            for key in list(cache_settings.keys()):
                if key.endswith(".type"):
                    cache_settings[key] = "ext:mongodb"
            cache_settings["search.type"] = "ext:mongodb"
            for region in ("medium", "longer", "static"):
                cache_settings["%s.type" % region] = "mongodb_gridfs"
        else:
            # Preserve an explicit global cache type from the configuration file.
            if "type" not in cache_settings:
                cache_settings["type"] = "ext:mongodb"
                cache_settings.setdefault("search.type", "ext:mongodb")
                for region in ("medium", "longer", "static"):
                    cache_settings.setdefault("%s.type" % region, "mongodb_gridfs")
        cache_settings.setdefault("sparse_collection", True)
    elif isinstance(url, str) and url.startswith("memory://"):
        if environment_cache_url:
            cache_settings["type"] = "memory"
            for key in list(cache_settings.keys()):
                if key.endswith(".type"):
                    cache_settings[key] = "memory"
        else:
            cache_settings.setdefault("type", "memory")
    elif "type" not in cache_settings:
        cache_settings["type"] = "file"

    coerce_cache_params(cache_settings)

    default_cache_directory = None
    configured_regions = []
    for region in cache_settings["regions"]:
        if not region:
            continue
        region_settings = {
            "data_dir": cache_settings.get("data_dir"),
            "lock_dir": cache_settings.get("lock_dir"),
            "expire": cache_settings.get("expire", 60),
            "enabled": cache_settings["enabled"],
            "key_length": cache_settings.get("key_length", 250),
            "type": cache_settings.get("type"),
            "url": cache_settings.get("url"),
        }
        if "sparse_collection" in cache_settings:
            region_settings["sparse_collection"] = cache_settings["sparse_collection"]
        region_prefix = "%s." % region
        for key in list(cache_settings.keys()):
            if key.startswith(region_prefix):
                region_settings[key[len(region_prefix):]] = cache_settings.pop(key)
        if environment_cache_url:
            region_settings["url"] = environment_cache_url

        # Only create the platform cache directory for effective file regions
        # that did not configure their own directory paths.
        if (
            region_settings.get("type") == "file"
            and region_settings.get("data_dir") is None
            and region_settings.get("lock_dir") is None
        ):
            if default_cache_directory is None:
                default_cache_directory = get_cache_directory()
            region_settings["data_dir"] = os.path.join(default_cache_directory, "data")
            region_settings["lock_dir"] = os.path.join(default_cache_directory, "lock")

        coerce_cache_params(region_settings)
        cache_regions[region] = region_settings
        configured_regions.append(region_settings)

    if any(region.get("type") == "mongodb_gridfs" for region in configured_regions):
        from patzilla.util.database.beaker_mongodb_gridfs import patch_gridfs_backend
        patch_gridfs_backend()


def client_cache_region(region, *deco_args):
    """
    Like `beaker.cache.cache_region`, but the first argument, an API client
    object, is excluded from the cache key. Cache keys stay the same as without it.
    """

    def decorate(func):
        namespace = func_namespace(func)
        signature = func_signature(func)

        @functools.wraps(func)
        def cached(client, *args, **kwargs):
            settings = cache_regions.get(region)
            if settings is None:
                raise BeakerException("Cache region not configured: %s" % region)
            if not settings.get("enabled", True):
                return func(client, *args, **kwargs)
            if kwargs:
                args, kwargs = bindfuncargs(signature, (client, *args), kwargs)
                args = args[1:]
            key = " ".join(map(str, chain(deco_args, args, [f"{k}:{v}" for k, v in kwargs.items()])))
            if len(key) + len(namespace) > int(settings.get("key_length", DEFAULT_CACHE_KEY_LENGTH)):
                key = sha1(key.encode("utf-8")).hexdigest()
            cache = Cache._get_cache(namespace, settings)
            return cache.get_value(key, createfunc=lambda: func(client, *args, **kwargs))

        return cached

    return decorate
