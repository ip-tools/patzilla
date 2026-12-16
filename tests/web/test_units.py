from pathlib import Path
from types import SimpleNamespace

import pytest
from beaker.cache import cache_regions

from patzilla.boot.cache import client_cache_region, configure_cache_backend
from patzilla.navigator.settings import GlobalSettings
from patzilla.web.dependencies import prefers_xml
from patzilla.web.settings import WebSettings
from patzilla.web.state import build_state


@pytest.mark.parametrize("accept,expected", [
    ("", False),
    ("*/*", False),
    ("application/json, text/javascript, */*; q=0.01", False),
    ("text/xml", True),
    ("application/xml;q=0.9, application/json;q=0.5", True),
    ("application/json, application/xml;q=0.9", False),
])
def test_prefers_xml(accept, expected):
    request = SimpleNamespace(headers={"accept": accept})
    assert prefers_xml(request) is expected  # ty: ignore[invalid-argument-type]


def test_client_cache_region_excludes_client_from_key():
    configure_cache_backend("memory")
    calls = []

    @client_cache_region("search")
    def fetch(client, document, xml=False):
        calls.append((client, document, xml))
        return document

    assert fetch("client-1", "EP666666") == "EP666666"
    assert fetch("client-2", "EP666666") == "EP666666"
    assert fetch("client-1", "EP666666", xml=True) == "EP666666"
    assert fetch("client-2", "EP666666", True) == "EP666666"
    assert calls == [("client-1", "EP666666", False), ("client-1", "EP666666", True)]


def test_build_state_without_mongodb_uses_memory_cache(tmp_path):
    """
    Proof that the web application starts without MongoDB, using the in-memory
    cache, and disables per-user usage accounting.
    """
    configfile = tmp_path / "patzilla.ini"
    configfile.write_text(
        "\n".join([
            "[app:main]",
            "flavor = web",
            "cache.type = memory",
            "cache.regions = search",
            "",
            "[ip_navigator]",
            "datasources = ops",
            "",
        ]),
        encoding="utf-8",
    )

    state = build_state(WebSettings.from_ini(configfile))

    assert state.metrics is None
    assert cache_regions["search"]["type"] == "memory"


def test_default_docker_configuration():
    """
    Proof that the configuration built into the container image stays parseable
    and independent of external services.
    """
    configfile = Path(__file__).parents[2] / "release" / "oci" / "patzilla-minimal.ini"

    settings = WebSettings.from_ini(configfile)
    global_settings = GlobalSettings(str(configfile))
    datasource = global_settings.datasource_settings.datasource

    assert settings.flavor == "web"
    assert settings.mongodb_uri is None
    assert global_settings.datasource_settings.datasources == [
        "ops", "depatisnet", "espacenet", "ificlaims", "depatech", "uspto",
    ]
    assert datasource.ops.fulltext_enabled is True
    assert datasource.espacenet.fulltext_countries == ["DE", "US"]
    assert datasource.ificlaims.fulltext_countries == ["BE", "CA", "CN", "FR", "GB", "IN", "JP", "KR", "LU", "NL", "RU"]
