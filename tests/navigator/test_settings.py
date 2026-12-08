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


def test_datasource_settings_hides_api_key():
    """Test datasource settings hides api key."""
    runtime = RuntimeSettings.__new__(RuntimeSettings)
    runtime.settings = SimpleNamespace(datasource_settings=SmartMunch.munchify({
        "datasources": ["uspto"],
        "datasource": {
            "uspto": {
                "api_key": "secret",
                "api_uri": "https://api.uspto.gov",
            }
        },
    }))

    settings = runtime.datasource_settings()

    assert settings.datasource.uspto.api_uri == "https://api.uspto.gov"
    assert "api_key" not in settings.datasource.uspto


def test_datasource_settings_hides_configured_protected_fields():
    """Test datasource settings hides configured protected fields."""
    runtime = RuntimeSettings.__new__(RuntimeSettings)
    runtime.settings = SimpleNamespace(datasource_settings=SmartMunch.munchify({
        "datasources": ["uspto"],
        "protected_fields": ["api_uri"],
        "datasource": {
            "uspto": {
                "api_key": "secret",
                "api_uri": "https://api.uspto.gov",
            }
        },
    }))

    settings = runtime.datasource_settings()

    assert "api_key" not in settings.datasource.uspto
    assert "api_uri" not in settings.datasource.uspto
    assert "protected_fields" not in settings
