# -*- coding: utf-8 -*-
"""
Integration tests for the MongoDB GridFS Beaker cache backend.

These exercise caching operations against a real MongoDB instance using
PyMongo 4, including the compatibility patch used by PatZilla.
"""
import uuid

import pytest
from beaker.cache import Cache
from mongodb_gridfs_beaker import MongoDBGridFSNamespaceManager
from pymongo import MongoClient

from patzilla.util.database.beaker_mongodb_gridfs import patch_gridfs_backend


@pytest.fixture
def gridfs_cache(mongo_container, tmp_path):
    database_name = "patzilla_gridfs_{}".format(uuid.uuid4().hex)
    username = "gridfs-user"
    password = "gridfs-password"

    admin_client = MongoClient(mongo_container.get_connection_url())
    admin_client[database_name].command(
        "createUser",
        username,
        pwd=password,
        roles=[{"role": "readWrite", "db": database_name}],
    )

    host = mongo_container.get_container_host_ip()
    port = mongo_container.get_exposed_port(27017)
    url = "mongodb://{}:{}@{}:{}/{}.cache".format(
        username, password, host, port, database_name
    )

    patch_gridfs_backend()
    manager = MongoDBGridFSNamespaceManager("patzilla-test", url=url, lock_dir=str(tmp_path))
    try:
        yield manager
    finally:
        admin_client.drop_database(database_name)
        admin_client.close()


def test_gridfs_cache_operations(gridfs_cache):
    cache = gridfs_cache

    cache.set_value("document", {"number": "EP666666", "pages": [1, 2]})
    assert "document" in cache
    assert cache["document"] == {"number": "EP666666", "pages": [1, 2]}
    assert cache.keys() == ["document"]
    assert cache.files_ids("document")

    cache.set_value("expiring", "value", expiretime=60)
    assert cache["expiring"] == "value"

    cache["second"] = "another value"
    assert cache["second"] == "another value"

    del cache["document"]
    assert "document" not in cache
    assert cache["second"] == "another value"
    assert sorted(cache.keys()) == ["expiring", "second"]


def test_gridfs_cache_supports_beaker_byte_keys(gridfs_cache):
    """
    Beaker encodes cache keys as bytes before passing them to the backend.
    Recent PyMongo/GridFS versions reject byte filenames, so the adapter
    needs to decode them again.
    """
    cache = gridfs_cache

    cache.set_value(b"document", {"number": "EP666666"})
    assert b"document" in cache
    assert cache[b"document"] == {"number": "EP666666"}
    assert cache.keys() == ["document"]
    assert cache.files_ids(b"document")

    del cache[b"document"]
    assert b"document" not in cache


def test_beaker_cache_with_gridfs_backend(gridfs_cache):
    """
    Exercise the real Beaker cache path, which encodes string keys as bytes.
    """
    cache = Cache("patzilla-test")
    cache.namespace = gridfs_cache
    calls = []

    def create_value():
        calls.append(True)
        return {"number": "EP666666"}

    assert cache.get_value("document", createfunc=create_value) == {"number": "EP666666"}
    assert cache.get_value("document", createfunc=create_value) == {"number": "EP666666"}
    assert calls == [True]
    assert gridfs_cache.keys() == ["document"]
