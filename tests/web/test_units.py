import os
from pathlib import Path
from types import SimpleNamespace

import pytest
from beaker.cache import cache_regions

from patzilla.boot.cache import client_cache_region, configure_cache_backend, configure_cache_regions
from patzilla.navigator.settings import DEFAULT_DATASOURCE_SETTINGS, GlobalSettings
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


def test_build_state_without_mongodb_uses_memory_cache(tmp_path, monkeypatch):
    """
    Proof that the web application starts without MongoDB, using the in-memory
    cache, and disables per-user usage accounting.
    """
    clear_patzilla_environment(monkeypatch)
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


def test_default_docker_configuration(monkeypatch):
    """
    Proof that the configuration built into the container image stays parseable
    and independent of external services.
    """
    clear_patzilla_environment(monkeypatch)
    configfile = Path(__file__).parents[2] / "release" / "oci" / "patzilla-minimal.ini"

    settings = WebSettings.from_ini(configfile)
    global_settings = GlobalSettings(str(configfile))
    datasource = global_settings.datasource_settings.datasource

    assert settings.flavor == "web"
    assert settings.mongodb_uri is None
    assert global_settings.datasource_settings.datasources == [
        "ops", "depatisnet", "espacenet", "ificlaims", "depatech", "uspto",
    ]
    assert (settings.server.host, settings.server.port) == ("0.0.0.0", 6543)
    assert datasource.ops.fulltext_enabled is True
    assert datasource.espacenet.fulltext_enabled is False
    assert datasource.espacenet.fulltext_countries == ["DE", "US"]
    assert datasource.ificlaims.fulltext_enabled is False
    assert datasource.ificlaims.fulltext_countries == ["BE", "CA", "CN", "FR", "GB", "IN", "JP", "KR", "LU", "NL", "RU"]
    assert datasource.ificlaims.details_enabled is True
    assert datasource.ificlaims.details_countries == ["CN", "IN", "KR"]


def clear_patzilla_environment(monkeypatch):
    """Remove PatZilla environment variables, for deterministic defaults."""
    for variable in ("PATZILLA_CONFIG", "PATZILLA_DATABASE_URI", "PATZILLA_CACHE_URI"):
        monkeypatch.delenv(variable, raising=False)


def snapshot_cache_regions():
    """Return a copy of the process-wide Beaker cache regions."""
    return {name: dict(settings) for name, settings in cache_regions.items()}


def restore_cache_regions(snapshot):
    """Restore the process-wide Beaker cache regions after a test."""
    cache_regions.clear()
    cache_regions.update(snapshot)


def test_web_settings_from_environment_defaults(monkeypatch):
    """Web settings work without a configuration file."""
    clear_patzilla_environment(monkeypatch)

    settings = WebSettings.from_environment()

    assert settings.configfile is None
    assert settings.flavor == "web"
    assert settings.mongodb_uri is None
    assert settings.app == {}
    assert settings.proxy is None
    assert (settings.server.host, settings.server.port) == ("127.0.0.1", 6543)


def test_web_settings_environment_overrides(monkeypatch, tmp_path):
    """Essential database and cache settings are read from the environment."""
    clear_patzilla_environment(monkeypatch)
    monkeypatch.setenv("PATZILLA_DATABASE_URI", "mongodb://db.example/patzilla")
    monkeypatch.setenv("PATZILLA_CACHE_URI", "mongodb://cache.example/beaker.cache")

    settings = WebSettings.from_environment()
    assert settings.mongodb_uri == "mongodb://db.example/patzilla"
    assert settings.app["mongodb.patzilla.uri"] == "mongodb://db.example/patzilla"
    assert settings.app["cache.url"] == "mongodb://cache.example/beaker.cache"

    configfile = tmp_path / "patzilla.ini"
    configfile.write_text(
        "[app:main]\n"
        "mongodb.patzilla.uri = mongodb://file.example/patzilla\n"
        "cache.url = mongodb://file.example/beaker.cache\n",
        encoding="utf-8",
    )
    settings = WebSettings.from_ini(configfile)
    assert settings.mongodb_uri == "mongodb://db.example/patzilla"
    assert settings.app["cache.url"] == "mongodb://cache.example/beaker.cache"


def test_zero_configuration_defaults(monkeypatch):
    """Built-in settings start PatZilla with OPS and DEPATISnet."""
    clear_patzilla_environment(monkeypatch)

    settings = WebSettings.from_environment()
    global_settings = GlobalSettings()

    assert settings.configfile is None
    assert global_settings.configfile is None
    assert global_settings.application_settings.ip_navigator.datasources == "ops, depatisnet"
    assert global_settings.datasource_settings.datasources == ["ops", "depatisnet"]
    assert global_settings.datasource_settings.datasource.ops.fulltext_enabled is True
    assert global_settings.datasource_settings.datasource.ops.fulltext_countries == [
        "EP", "WO", "AT", "BE", "BG", "CA", "CH", "CY", "CZ", "DK", "EE",
        "ES", "FR", "GB", "GR", "HR", "IE", "IT", "LT", "LU", "MC", "MD",
        "ME", "NO", "PL", "PT", "RO", "RS", "SE", "SK",
    ]
    assert "espacenet" not in global_settings.datasource_settings.datasource


def test_datasource_capability_defaults(tmp_path, monkeypatch):
    """Datasource capabilities have defaults, with full texts disabled for Espacenet and IFI CLAIMS."""
    clear_patzilla_environment(monkeypatch)
    configfile = tmp_path / "patzilla.ini"
    configfile.write_text(
        "[ip_navigator]\n"
        "datasources = ops, espacenet, ificlaims\n"
        "[datasource:espacenet]\n"
        "fulltext_enabled = true\n",
        encoding="utf-8",
    )

    global_settings = GlobalSettings(str(configfile))
    datasource = global_settings.datasource_settings.datasource

    assert datasource.ops.fulltext_enabled is True
    assert datasource.ops.details_enabled is False
    assert datasource.espacenet.fulltext_enabled is True
    assert datasource.espacenet.fulltext_countries == ["DE", "US"]
    assert datasource.ificlaims.fulltext_enabled is False
    assert datasource.ificlaims.fulltext_countries == DEFAULT_DATASOURCE_SETTINGS["ificlaims"]["fulltext_countries"]
    assert datasource.ificlaims.details_enabled is True
    assert datasource.ificlaims.details_countries == ["CN", "IN", "KR"]


def test_default_cache_uses_filesystem(monkeypatch, tmp_path):
    """Without cache configuration, use a local filesystem cache in the platform cache directory."""
    clear_patzilla_environment(monkeypatch)
    snapshot = snapshot_cache_regions()
    monkeypatch.setattr("patzilla.boot.cache.get_cache_directory", lambda testing=False: str(tmp_path))
    try:
        configure_cache_regions({})

        for region in ("search", "medium", "longer", "static"):
            assert cache_regions[region]["type"] == "file"
            assert cache_regions[region]["data_dir"] == str(tmp_path / "data")
            assert cache_regions[region]["lock_dir"] == str(tmp_path / "lock")
            assert cache_regions[region]["data_dir"] is not None
        assert cache_regions["search"]["expire"] == 7200
        assert cache_regions["medium"]["expire"] == 86400
        assert cache_regions["longer"]["expire"] == 604800
        assert cache_regions["static"]["expire"] == 2592000
    finally:
        restore_cache_regions(snapshot)


def test_cache_preserves_global_expire(monkeypatch):
    """Explicit global expiration applies to all regions instead of baseline per-region defaults."""
    clear_patzilla_environment(monkeypatch)
    snapshot = snapshot_cache_regions()
    try:
        configure_cache_regions({
            "cache.type": "memory",
            "cache.expire": "300",
            "cache.regions": "search, medium",
        })

        assert cache_regions["search"]["expire"] == 300
        assert cache_regions["medium"]["expire"] == 300
    finally:
        restore_cache_regions(snapshot)


def test_file_cache_preserves_data_dir_lock_derivation(monkeypatch, tmp_path):
    """An explicit data directory keeps Beaker's lock directory derivation."""
    clear_patzilla_environment(monkeypatch)
    snapshot = snapshot_cache_regions()
    data_dir = tmp_path / "custom-cache"
    monkeypatch.setattr(
        "patzilla.boot.cache.get_cache_directory",
        lambda testing=False: pytest.fail("platform cache directory should not be used"),
    )
    try:
        configure_cache_regions({
            "cache.type": "file",
            "cache.data_dir": str(data_dir),
            "cache.regions": "search",
        })

        assert cache_regions["search"]["data_dir"] == str(data_dir)
        assert cache_regions["search"]["lock_dir"] is None
    finally:
        restore_cache_regions(snapshot)


def test_cache_uri_overrides_explicit_region_types(monkeypatch):
    """An environment cache URI selects the backend regardless of explicit region types."""
    clear_patzilla_environment(monkeypatch)
    monkeypatch.setenv("PATZILLA_CACHE_URI", "memory://")
    snapshot = snapshot_cache_regions()
    try:
        configure_cache_regions({
            "cache.url": "mongodb://ini.example/beaker",
            "beaker.cache.url": "mongodb://alias.example/beaker",
            "cache.regions": "search, medium",
            "cache.search.type": "ext:mongodb",
            "cache.medium.type": "mongodb_gridfs",
            "cache.search.url": "mongodb://region.example/beaker",
            "cache.search.expire": "10",
        })

        assert cache_regions["search"]["type"] == "memory"
        assert cache_regions["medium"]["type"] == "memory"
        assert cache_regions["search"]["url"] == "memory://"
        assert cache_regions["search"]["expire"] == 10
    finally:
        restore_cache_regions(snapshot)


def test_cache_ini_preserves_explicit_region_types(monkeypatch):
    """Configuration-file region types remain authoritative without an environment override."""
    clear_patzilla_environment(monkeypatch)
    snapshot = snapshot_cache_regions()
    try:
        configure_cache_regions({
            "cache.url": "mongodb://ini.example/beaker",
            "cache.regions": "search, medium",
            "cache.search.type": "memory",
        })

        assert cache_regions["search"]["type"] == "memory"
        assert cache_regions["medium"]["type"] == "mongodb_gridfs"
    finally:
        restore_cache_regions(snapshot)


def test_cache_ini_preserves_explicit_global_type(monkeypatch):
    """Configuration-file global cache type is not overridden by MongoDB URL inference."""
    clear_patzilla_environment(monkeypatch)
    snapshot = snapshot_cache_regions()
    try:
        configure_cache_regions({
            "cache.type": "memory",
            "cache.url": "mongodb://ini.example/beaker",
            "cache.regions": "search, medium",
        })

        assert cache_regions["search"]["type"] == "memory"
        assert cache_regions["medium"]["type"] == "memory"
    finally:
        restore_cache_regions(snapshot)


def test_config_file_without_datasources_has_no_defaults(tmp_path, monkeypatch):
    """Configuration files keep explicit datasource selection without no-file defaults."""
    clear_patzilla_environment(monkeypatch)
    configfile = tmp_path / "patzilla.ini"
    configfile.write_text("[app:main]\nflavor = web\n", encoding="utf-8")

    global_settings = GlobalSettings(str(configfile))

    assert global_settings.datasource_settings.datasources == []


def test_mongodb_cache_environment_overrides_custom_region(monkeypatch):
    """A MongoDB environment URI also overrides custom region types and URLs."""
    clear_patzilla_environment(monkeypatch)
    monkeypatch.setenv("PATZILLA_CACHE_URI", "mongodb://cache.example/beaker.cache")
    snapshot = snapshot_cache_regions()
    try:
        configure_cache_regions({
            "cache.regions": "custom",
            "cache.custom.type": "memory",
            "cache.custom.url": "memory://",
        })

        assert cache_regions["custom"]["type"] == "ext:mongodb"
        assert cache_regions["custom"]["url"] == "mongodb://cache.example/beaker.cache"
    finally:
        restore_cache_regions(snapshot)


def test_cache_region_overrides_avoid_platform_directory(monkeypatch, tmp_path):
    """Region-specific backends do not create the platform cache directory."""
    clear_patzilla_environment(monkeypatch)
    snapshot = snapshot_cache_regions()
    data_dir = tmp_path / "medium-cache"
    monkeypatch.setattr(
        "patzilla.boot.cache.get_cache_directory",
        lambda testing=False: pytest.fail("platform cache directory should not be used"),
    )
    try:
        configure_cache_regions({
            "cache.regions": "search, medium",
            "cache.search.type": "memory",
            "cache.medium.type": "file",
            "cache.medium.data_dir": str(data_dir),
        })

        assert cache_regions["search"]["type"] == "memory"
        assert cache_regions["search"]["data_dir"] is None
        assert cache_regions["medium"]["type"] == "file"
        assert cache_regions["medium"]["data_dir"] == str(data_dir)
        assert cache_regions["medium"]["lock_dir"] is None
    finally:
        restore_cache_regions(snapshot)


def test_mongodb_cache_environment(monkeypatch):
    """A MongoDB cache URI selects MongoDB cache backends and initializes GridFS."""
    clear_patzilla_environment(monkeypatch)
    monkeypatch.setenv("PATZILLA_CACHE_URI", "mongodb://cache.example/beaker.cache")
    patches = []
    monkeypatch.setattr(
        "patzilla.util.database.beaker_mongodb_gridfs.patch_gridfs_backend",
        lambda: patches.append(True),
    )
    snapshot = snapshot_cache_regions()
    try:
        settings = WebSettings.from_environment()
        configure_cache_regions(settings.app)

        assert cache_regions["search"]["type"] == "ext:mongodb"
        for region in ("medium", "longer", "static"):
            assert cache_regions[region]["type"] == "mongodb_gridfs"
            assert cache_regions[region]["url"] == "mongodb://cache.example/beaker.cache"
        assert patches == [True]
    finally:
        restore_cache_regions(snapshot)


def test_build_state_without_configuration(monkeypatch, tmp_path):
    """The web application starts with built-in settings, local cache, and without MongoDB."""
    clear_patzilla_environment(monkeypatch)
    monkeypatch.setattr("patzilla.boot.cache.get_cache_directory", lambda testing=False: str(tmp_path))
    snapshot = snapshot_cache_regions()
    try:
        state = build_state(WebSettings.from_environment())

        assert state.settings.configfile is None
        assert state.settings.flavor == "web"
        assert state.datasource_settings.datasources == ["ops", "depatisnet"]
        assert state.metrics is None
        assert state.templates is not None
        assert cache_regions["search"]["type"] == "file"
    finally:
        restore_cache_regions(snapshot)


def test_serve_without_configuration(monkeypatch):
    """The uvicorn entrypoint starts with built-in defaults and clears stale config pointers."""
    from patzilla.web import server

    clear_patzilla_environment(monkeypatch)
    calls = {}
    monkeypatch.setattr(server.uvicorn, "run", lambda *args, **kwargs: calls.update(kwargs))

    server.serve()

    assert "PATZILLA_CONFIG" not in os.environ
    assert (calls["host"], calls["port"]) == ("127.0.0.1", 6543)
