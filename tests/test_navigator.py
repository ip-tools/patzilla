"""
Integration tests for the navigator application.
"""
import json
import re

from fastapi.testclient import TestClient

from patzilla.web.app import create_app
from patzilla.web.settings import WebSettings

from tests.conftest import WEB_CONFIGURATION


def test_navigator_standalone(web_client):
    response = web_client.get("/navigator/")
    assert response.status_code == 200
    assert "var navigator_configuration" in response.text


def test_navigator_exposes_resolved_pdf_mode(web_client):
    """Expose the server-resolved navigator mode before the frontend bundle."""
    response = web_client.get("/navigator/?mode=print")
    assert 'data-pdf-mode="print"' in response.text

    response = web_client.get("/navigator/?mode=print&mode=")
    assert 'data-pdf-mode=""' in response.text

    response = web_client.get("/navigator/?mode=liveview&mode=print")
    assert 'data-pdf-mode="print"' in response.text


def test_navigator_app(app_environment):
    assert app_environment["settings"].flavor == "minimal"


def test_navigator_web(web_environment):
    assert web_environment["settings"].flavor == "web"
    assert web_environment["state"].templates is not None


def test_navigator_configuration_omits_datasource_credentials(tmp_path):
    """
    The browser configuration publishes only the datasource fields used by the
    frontend, so credentials and upstream API URIs cannot leak.
    """
    configuration = WEB_CONFIGURATION + """
[datasource:ops]
api_uri             = https://ops.example.org
api_consumer_key    = consumer-key
api_consumer_secret = consumer-secret
"""
    configfile = tmp_path / "patzilla.ini"
    configfile.write_text(configuration)

    with TestClient(create_app(WebSettings.from_ini(configfile)), base_url="http://patzilla.example.org") as client:
        response = client.get("/navigator/")
        assert response.status_code == 200

    match = re.search(r"var navigator_configuration = (.*);", response.text)
    assert match
    payload = json.loads(match.group(1))

    assert payload["system"]["datasource"]["ops"] == {
        "fulltext_enabled": True,
        "fulltext_countries": [
            "EP", "WO", "AT", "BE", "BG", "CA", "CH", "CY", "CZ", "DK", "EE",
            "ES", "FR", "GB", "GR", "HR", "IE", "IT", "LT", "LU", "MC", "MD",
            "ME", "NO", "PL", "PT", "RO", "RS", "SE", "SK",
        ],
        "details_enabled": False,
        "details_countries": [],
    }
    assert "ops.example.org" not in response.text
    assert "consumer-key" not in response.text
    assert "consumer-secret" not in response.text
