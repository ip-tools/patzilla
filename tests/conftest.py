# -*- coding: utf-8 -*-
# (c) 2022 Andreas Motl <andreas.motl@ip-tools.org>
"""
Configure and bootstrap the test harness.

The most important topics are:

a) bringing up a Pyramid environment at runtime.
b) configuring the application object cache at runtime.
"""
import logging
import os
import uuid

import mongoengine
import pytest
from testcontainers.community.mongodb import MongoDbContainer

from patzilla.boot.cache import configure_cache_backend, get_cache_directory
from patzilla.boot.config import BootConfiguration
from patzilla.boot.framework import pyramid_setup, pyramid_dispatch_events

logger = logging.getLogger(__name__)


@pytest.fixture(scope="session")
def app_environment():
    """
    Provide and configure a Pyramid environment at runtime, a minimal application flavor.
    """
    return pyramid_setup(bootconfiguration=BootConfiguration(flavor="minimal", datasources=["ops", "ificlaims"]))


@pytest.fixture(scope="function")
def app_request(app_environment):

    env = app_environment

    # Reset the errors recorded within the request object.
    request = env['request']
    del request.errors[:]

    # Make sure each test case has a fresh environment.
    pyramid_dispatch_events(env)

    return request


@pytest.fixture(scope="session")
def web_environment():
    """
    Provide and configure a Pyramid environment at runtime, this time the full web application flavor.
    """
    return pyramid_setup(bootconfiguration=BootConfiguration(flavor="web", datasources=["ops", "ificlaims"]))


@pytest.fixture(scope='session', autouse=True)
def enable_app_cache_backend(pyt_options):
    """
    Enable application object cache through a session-wide fixture.
    """
    logger.info("Enabling application object cache backend: {}".format(pyt_options.cache_backend))
    configure_cache_backend(pyt_options.cache_backend, cache_directory=pyt_options.cache_directory, clear_cache=pyt_options.cache_clear)


class PytestOptionWrapper:
    """
    Wrap custom pytest options for easier read access.
    Also provide sensible default values here.
    """

    def __init__(self, config):
        self.config = config

    @property
    def cache_backend(self):
        return self.config.getoption("--app-cache-backend") or "memory"

    @property
    def cache_directory(self):
        return self.config.getoption("--app-cache-directory")

    @property
    def cache_clear(self):
        return self.config.getoption("--app-cache-clear") or False


@pytest.fixture(scope="session")
def pyt_options(request):
    """
    Fixture for providing a PytestOptionWrapper instance.
    """
    return PytestOptionWrapper(request.config)


def pytest_addoption(parser):
    """
    Add custom options to pytest.


    1. Application object cache options

    --app-cache-backend:   Choose application cache backend (memory, filesystem).
                           Default: memory.

    --app-cache-directory: Choose application cache directory (when `filesystem` is selected).
                           Default: `${platformdirs.user_cache_dir}/patzilla/cache`

    --app-cache-clear:     Clear the application cache before invoking the test suite.
                           Default: false.

    """
    parser.addoption("--app-cache-backend", type=str, required=False, default="memory",
                     help="Choose application cache backend (memory, filesystem)")
    parser.addoption("--app-cache-directory", type=str, required=False, default=get_cache_directory(testing=True),
                     help="Choose application cache directory (when `filesystem` is selected)")
    parser.addoption("--app-cache-clear", action="store_true", default=False,
                     help="Clear the application cache before invoking the test suite")


def pytest_report_header(config):
    """
    Report about application object cache settings at the beginning of the test suite run.
    """
    options = PytestOptionWrapper(config)
    lines = [
        "app-cache-backend:   {}".format(options.cache_backend),
        "app-cache-directory: {}".format(options.cache_directory),
        "app-cache-clear:     {}".format(options.cache_clear),
    ]
    return lines


@pytest.fixture(scope="session")
def mongo_container():
    with MongoDbContainer("docker.io/mongo:9") as container:
        yield container


@pytest.fixture
def mongo_db(mongo_container):
    """
    Ephemeral MongoDB container and isolated database for MongoEngine tests.
    """
    # The identity documents use MongoEngine's default connection alias.
    mongoengine.disconnect(alias="default")
    database_name = f"patzilla_test_{uuid.uuid4().hex}"
    client = mongoengine.connect(
        db=database_name,
        alias="default",
        host=mongo_container.get_connection_url(),
        authentication_source="admin",
    )
    try:
        yield client[database_name]
    finally:
        try:
            client.drop_database(database_name)
        finally:
            mongoengine.disconnect(alias="default")


# When running software tests, mask specific environment variables.
if "PATZILLA_CONFIG" in os.environ:
    del os.environ["PATZILLA_CONFIG"]
