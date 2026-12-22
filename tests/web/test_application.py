"""
Integration tests for the web application, see `patzilla.web`.
"""
from fastapi.testclient import TestClient

from patzilla.web.app import create_app
from patzilla.web.settings import WebSettings

from tests.conftest import WEB_CONFIGURATION

# The routes of the former Pyramid application in matching order, with their HTTP methods.
PYRAMID_ROUTES = [
    ('favicon', []),
    ('admin-user-create', []),
    ('login', []),
    ('auth', []),
    ('auth-magic-verify', []),
    ('logout', []),
    ('help-hotkeys', []),
    ('help-ificlaims', []),
    ('patentsearch', []),
    ('embedded-item', []),
    ('embedded-list', []),
    ('patentview', []),
    ('patentsearch-vanity', []),
    ('patentsearch-quick', []),
    ('patentsearch-quick2', []),
    ('static', []),
    ('auth-root', []),
    ('auth-magic-verify-root', []),
    ('logout-root', []),
    ('jump-office', []),
    ('status_espacenet', ['GET']),
    ('sip-published-data-crawl', ['GET', 'POST']),
    ('sip-published-data-search', ['GET', 'POST']),
    ('opaquelinks-token', ['POST']),
    ('opaquelinks-verify', ['POST']),
    ('admin-users-email-service', ['GET']),
    ('ops-usage', ['GET']),
    ('analytics-applicants-distinct', ['GET']),
    ('analytics-daterange', ['GET']),
    ('analytics-applicant-family', ['GET']),
    ('drawing', ['GET']),
    ('pdf', ['GET']),
    ('depatech-published-data-crawl', ['GET', 'POST']),
    ('depatech-published-data-search', ['GET', 'POST']),
    ('status_depatech', ['GET']),
    ('depatisconnect-abstract', ['GET']),
    ('depatisconnect-claims', ['GET']),
    ('depatisconnect-description', ['GET']),
    ('depatisnet-published-data-crawl', ['GET', 'POST']),
    ('depatisnet-published-data-search', ['GET', 'POST']),
    ('dpma-register', ['GET']),
    ('status_depatisconnect', ['GET']),
    ('status_depatisnet', ['GET']),
    ('status_dpmaregister', ['GET']),
    ('espacenet-abstract', ['GET']),
    ('espacenet-claims', ['GET']),
    ('espacenet-description', ['GET']),
    ('google-published-data-search', ['GET']),
    ('ificlaims-deliver', ['GET']),
    ('ificlaims-download', ['GET']),
    ('ificlaims-published-data-crawl', ['GET', 'POST']),
    ('ificlaims-published-data-search', ['GET', 'POST']),
    ('status_ificlaims', ['GET']),
    ('ops-claims', ['GET']),
    ('ops-description', ['GET']),
    ('ops-family-inpadoc', ['GET']),
    ('ops-fullimage', ['GET']),
    ('ops-image-info', ['GET']),
    ('ops-kindcodes', ['GET']),
    ('ops-pdf', ['GET']),
    ('ops-published-data-crawl', ['GET']),
    ('ops-published-data-search', ['GET']),
    ('ops-register', ['GET']),
    ('status_ops', ['GET']),
    ('status_uspto', ['GET']),
    ('publicationserver-pdf', ['GET']),
    ('uspto-document', ['GET']),
    ('uspto-published-data-crawl', ['GET']),
    ('uspto-published-data-search', ['GET', 'POST']),
    ('export-utility-service', ['POST']),
    ('issue-reporter-service', ['POST']),
    ('numberlist-utility-service', ['POST']),
    ('query-expression-utility-service', ['POST']),
    ('identity-auth', ['POST']),
    ('identity-logout', ['POST']),
    ('identity-magic-link', ['POST']),
    ('identity-pwhash', ['GET']),
    ('identity-session', ['GET']),
]


MINIMAL_CONFIGURATION = """
[app:main]
mongodb.patzilla.uri = mongodb://localhost:27017/patzilla_testing

[server:main]
host = 127.0.0.1
port = 6543
threads = 8
"""


def make_client(tmp_path, configuration=WEB_CONFIGURATION):
    """Create a test client for the web application."""
    path = tmp_path / "patzilla.ini"
    path.write_text(configuration)
    return TestClient(create_app(WebSettings.from_ini(path)), base_url="http://patzilla.example.org")


def test_settings(web_configfile):
    """Test settings."""
    settings = WebSettings.from_ini(web_configfile)
    assert settings.flavor == "web"
    assert settings.mongodb_uri == "mongodb://localhost:27017/patzilla_testing"
    assert settings.proxy is not None
    assert settings.proxy.trusted_hosts == "*"
    assert settings.proxy.root_path == ""
    assert (settings.server.host, settings.server.port, settings.server.threads) == ("127.0.0.1", 6543, 8)


def test_routes_match_pyramid(web_app):
    """
    The same routes as before, with the same HTTP methods. Page routes are matched in the same order.
    `portfolio-demo` has been served by traversal before, now it has an explicit route.
    """
    def flatten(routes):
        """Yield routes from nested routers."""
        for route in routes:
            nested = getattr(route, "original_router", None)
            yield from flatten(nested.routes) if nested is not None else [route]

    routes = []
    for route in flatten(web_app.router.routes):
        name = getattr(route, "name", None)
        if name in ("portfolio-demo", "openapi", "swagger_ui_html"):
            continue
        methods = sorted(route.methods) if route.path.startswith("/api/") else []
        if routes and routes[-1][0] == name:
            previous_methods = routes[-1][1]
            routes[-1] = (name, sorted(set(previous_methods) | set(methods)))
            continue
        routes.append((name, methods))
    pages = [route for route in routes if not route[1]]
    assert pages == [route for route in PYRAMID_ROUTES if not route[1]]
    assert sorted(routes) == sorted(PYRAMID_ROUTES)


def test_openapi_disabled_by_default(web_client):
    """Test openapi disabled by default."""
    assert web_client.get("/api/openapi.json").status_code == 404


def test_openapi_enabled(tmp_path):
    """Test openapi enabled."""
    with make_client(tmp_path, WEB_CONFIGURATION.replace("[app:main]\n", "[app:main]\napi.docs = true\n")) as client:
        schema = client.get("/api/openapi.json").json()
    assert "/api/ops/published-data/search" in schema["paths"]
    parameters = {p["name"] for p in schema["paths"]["/api/ops/published-data/search"]["get"]["parameters"]}
    assert {"expression", "constituents", "range", "family_swap_default"} <= parameters
    assert not any(path.startswith("/navigator") for path in schema["paths"])


def test_pages(web_client):
    """Test pages."""
    response = web_client.get("/navigator/login")
    assert response.status_code == 200
    assert "PatZilla" in response.text
    assert web_client.get("/navigator/help/hotkeys").status_code == 200
    assert web_client.get("/navigator/embed/item").status_code == 200
    assert web_client.get("/navigator/view/pn/EP666666").status_code == 200
    assert web_client.get("/portfolio-demo?query=foo").status_code == 200


def test_page_assets(web_client):
    """Every page includes the shared bootstrap assets, using development bundles."""
    pages = {
        "/navigator/": ("app-standalone", True),
        "/navigator/login": ("app-login", False),
        "/navigator/auth/magic/verify": ("app-login", False),
        "/navigator/help/hotkeys": ("app-help", False),
        "/navigator/embed/item": ("app-embedded", True),
        "/navigator/admin/user/create": ("app-admin", True),
    }
    for path, (bundle, has_configuration) in pages.items():
        response = web_client.get(path)
        assert response.status_code == 200
        assert '<script type="text/javascript" src="/static/assets/commons.bundle.js"></script>' in response.text
        assert f'<script type="text/javascript" src="/static/assets/{bundle}.bundle.js"></script>' in response.text
        assert '<link rel="stylesheet" href="/static/patzilla.css">' in response.text
        assert ".bundle.min.js" not in response.text
        assert ("var navigator_configuration =" in response.text) is has_configuration


def test_page_assets_release(tmp_path):
    """Release mode uses the minified bundles."""
    configuration = WEB_CONFIGURATION.replace("development_mode = true", "development_mode = false")
    with make_client(tmp_path, configuration) as client:
        response = client.get("/navigator/")
        assert response.status_code == 200
        assert '<script type="text/javascript" src="/static/assets/commons.bundle.min.js"></script>' in response.text
        assert '<script type="text/javascript" src="/static/assets/app-standalone.bundle.min.js"></script>' in response.text
        assert "/static/assets/commons.bundle.js" not in response.text
        assert "/static/assets/app-standalone.bundle.js" not in response.text


def test_pages_without_vendor(tmp_path):
    """
    Minimal configurations without any branding information render with generic defaults.
    https://github.com/ip-tools/patzilla/issues/219
    """
    with make_client(tmp_path, MINIMAL_CONFIGURATION) as client:
        response = client.get("/navigator/")
        assert response.status_code == 200
        assert "PatZilla" in response.text
        assert "var navigator_theme = {" in response.text

        response = client.get("/navigator/login")
        assert response.status_code == 200
        assert "PatZilla" in response.text


def test_footer_release_link(tmp_path, monkeypatch):
    """
    Development versions do not have a matching GitHub release, so link to the changelog.
    """
    monkeypatch.setattr("patzilla.navigator.settings.__version__", "0.170.0.post281+gf76af7ee.d20261207")
    with make_client(tmp_path, MINIMAL_CONFIGURATION) as client:
        response = client.get("/navigator/")
        assert response.status_code == 200
        assert "https://github.com/ip-tools/patzilla/blob/main/CHANGELOG.md" in response.text
        assert "https://github.com/ip-tools/patzilla/releases/tag/" not in response.text


def test_vanity_redirect(web_client):
    """Test vanity redirect."""
    response = web_client.get("/navigator/pn/EP666666", follow_redirects=False)
    assert response.status_code == 302
    assert response.headers["location"] == "/?query=pn%3DEP666666"
    assert web_client.get("/navigator/a/b/c.map", follow_redirects=False).status_code == 404


def test_static_files(web_client):
    """Test static files."""
    response = web_client.get("/static/patzilla.css")
    assert response.status_code == 200
    assert response.headers["cache-control"] == "max-age=0, must-revalidate, no-cache, no-store"
    assert response.headers["x-content-type-options"] == "nosniff"


def test_api_errors_use_envelope(web_client):
    """Test api errors use envelope."""
    response = web_client.get("/api/nonexistent")
    assert response.status_code == 404
    assert response.json() == {"status": "error", "errors": [
        {"location": "http", "name": "Not Found", "description": "Not Found"}]}

    response = web_client.get("/api/identity/auth")
    assert response.status_code == 405
    assert response.json()["errors"][0]["name"] == "Method Not Allowed"

    response = web_client.get("/api/google/published-data/search?range_begin=foo")
    assert response.status_code == 400
    assert response.json()["errors"][0]["location"] == "query"


def test_upstream_not_configured(web_client, monkeypatch):
    """Test upstream not configured."""
    for name in ("OPS_API_CONSUMER_KEY", "OPS_API_CONSUMER_SECRET"):
        monkeypatch.delenv(name, raising=False)
    response = web_client.get("/api/ops/EP666666/claims")
    assert response.status_code == 502
    assert response.json()["errors"][0]["description"] == "EPO OPS: Data source not enabled or not configured"


def test_uspto_not_configured(web_client, monkeypatch):
    """Test uspto not configured."""
    monkeypatch.delenv("USPTO_API_KEY", raising=False)
    response = web_client.get("/api/uspto/published-data/search?expression=test")
    assert response.status_code == 502
    assert response.json()["errors"][0]["description"] == "USPTO ODP: Data source not enabled or not configured"


def test_uspto_missing_api_key(tmp_path, monkeypatch):
    """The adapter is enabled conditionally: A missing key must not break the application."""
    monkeypatch.delenv("USPTO_API_KEY", raising=False)
    configuration = WEB_CONFIGURATION.replace(
        "datasources = ops, depatisnet, espacenet",
        "datasources = ops, depatisnet, espacenet, uspto",
    )
    with make_client(tmp_path, configuration) as client:
        response = client.get("/api/uspto/published-data/search?expression=test")
    assert response.status_code == 502
    assert response.json()["errors"][0]["description"] == "USPTO ODP: Data source not enabled or not configured"


def test_proxy_headers(web_client):
    """Test proxy headers."""
    response = web_client.post("/api/identity/magic-link", data={"email": "invalid"},
                               headers={"X-Forwarded-Proto": "https", "X-Forwarded-For": "192.0.2.1"})
    assert response.status_code == 400


def test_proxy_prefix(tmp_path):
    """Test proxy prefix."""
    configuration = WEB_CONFIGURATION.replace("trusted_hosts = *", "trusted_hosts = *\nroot_path = /patzilla")
    with make_client(tmp_path, configuration) as client:
        assert client.get("/patzilla/api/identity/session").json() == {"authenticated": False, "user": None}
