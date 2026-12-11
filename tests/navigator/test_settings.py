# -*- coding: utf-8 -*-
from types import SimpleNamespace

import pytest

from patzilla.navigator.settings import RuntimeSettings, SOFTWARE_CHANGES_URL, get_software_release_url
from patzilla.util.data.container import SmartMunch


@pytest.mark.parametrize(
    "version",
    [
        "0.170.0.post281+gf76af7ee.d20261207",
        "0.170.0.post281",
        "0.170.0.dev1",
    ],
)
def test_software_release_url_development_version(version):
    """Test software release url development version."""
    assert get_software_release_url(version) == SOFTWARE_CHANGES_URL


def test_software_release_url_release_version():
    """Test software release url release version."""
    assert get_software_release_url("0.170.0") == "https://github.com/ip-tools/patzilla/releases/tag/0.170.0"


def make_runtime_settings(datasource):
    """Create runtime settings for a single datasource."""
    datasource_info = {
        "fulltext_enabled": False,
        "fulltext_countries": [],
        "details_enabled": False,
        "details_countries": [],
    }
    datasource_info.update(datasource)

    runtime = RuntimeSettings.__new__(RuntimeSettings)
    runtime.settings = SimpleNamespace(datasource_settings=SmartMunch.munchify({
        "datasources": ["uspto"],
        "datasource": {"uspto": datasource_info},
        "total": {"fulltext_countries": [], "details_countries": []},
    }))
    return runtime


def test_datasource_settings_hides_api_key():
    """Datasource settings do not expose credentials or upstream API URIs."""
    runtime = make_runtime_settings({
        "api_key": "secret",
        "api_uri": "https://api.uspto.gov",
    })

    settings = runtime.datasource_settings()

    assert settings.datasource.uspto == {
        "fulltext_enabled": False,
        "fulltext_countries": [],
        "details_enabled": False,
        "details_countries": [],
    }
    assert "api_key" not in settings.datasource.uspto
    assert "api_uri" not in settings.datasource.uspto


def test_datasource_settings_ignores_protected_fields_setting():
    """The obsolete `datasources_protected_fields` setting has no effect."""
    runtime = make_runtime_settings({
        "api_key": "secret",
        "api_uri": "https://api.uspto.gov",
    })
    runtime.settings.datasource_settings.protected_fields = ["api_uri"]

    settings = runtime.datasource_settings()

    assert "api_key" not in settings.datasource.uspto
    assert "api_uri" not in settings.datasource.uspto
    assert "protected_fields" not in settings
