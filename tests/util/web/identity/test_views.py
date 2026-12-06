# ty: ignore[invalid-argument-type]
import base64
from unittest.mock import Mock
from urllib.parse import parse_qs, urlsplit

from starlette.responses import RedirectResponse, Response

import patzilla.util.web.identity.views as views
from patzilla.util.web.identity.config import AuthSettings
from patzilla.util.web.identity.magic_link import InvalidTokenError
from tests.util.web.identity.test_magic_link_core import _Page, _make_request, _state


def _mock_password_session(monkeypatch, user):
    monkeypatch.setattr(
        views, "authenticate_password", Mock(return_value=(user, "ok")))
    monkeypatch.setattr(
        views, "create_session", Mock(return_value=("session-token", Mock())))
    set_cookie = Mock()
    monkeypatch.setattr(views, "set_session_cookie", set_cookie)
    history = Mock()
    monkeypatch.setattr(views, "UserHistory", history)
    return set_cookie, history


def test_auth_form_login_success(monkeypatch):
    user = Mock(userid="u1", username="foo")
    set_cookie, history = _mock_password_session(monkeypatch, user)
    request = _make_request(
        method="POST", post={"username": "foo", "password": "bar", "came_from": "/dashboard"})

    response = views.auth_view(request, _state(), dict(request.params))

    assert isinstance(response, RedirectResponse)
    assert response.headers["location"] == "/dashboard"
    set_cookie.assert_called_once()
    assert set_cookie.call_args.args[1] == "session-token"
    history.assert_called_once_with(userid="u1", action="login")


def test_auth_form_login_failure_redirects_to_login(monkeypatch):
    monkeypatch.setattr(
        views, "authenticate_password", Mock(return_value=(None, "login-failed")))
    request = _make_request(
        method="POST", post={"username": "foo", "password": "wrong", "came_from": "/admin"})

    response = views.auth_view(request, _state(), dict(request.params))

    assert isinstance(response, RedirectResponse)
    location = urlsplit(response.headers["location"])
    assert location.path == "/login"
    assert parse_qs(location.query) == {
        "username": ["foo"],
        "error": ["true"],
        "reason": ["login-failed"],
        "came_from": ["/admin"],
    }


def test_auth_form_login_session_failure_redirects_to_login(monkeypatch):
    user = Mock(userid="u1", username="foo")
    monkeypatch.setattr(
        views, "authenticate_password", Mock(return_value=(user, "ok")))
    monkeypatch.setattr(
        views, "create_session", Mock(side_effect=RuntimeError("database unavailable")))
    request = _make_request(
        method="POST", post={"username": "foo", "password": "bar", "came_from": "/dashboard"})

    response = views.auth_view(request, _state(), dict(request.params))

    assert isinstance(response, RedirectResponse)
    assert parse_qs(urlsplit(response.headers["location"]).query)["reason"] == ["session-failed"]


def test_auth_basic_success_issues_session_cookie(monkeypatch):
    user = Mock(userid="u1", username="foo")
    set_cookie, _ = _mock_password_session(monkeypatch, user)
    request = _make_request(
        headers={"Authorization": "Basic " + base64.b64encode(b"foo:bar").decode("ascii")},
    )

    response = views.auth_view(request, _state(basic_auth_enabled=True), {})

    assert response.status_code == 200
    assert b"location.reload" in response.body
    set_cookie.assert_called_once()


def test_auth_basic_failure_returns_challenge(monkeypatch):
    monkeypatch.setattr(
        views, "authenticate_password", Mock(return_value=(None, "login-failed")))
    request = _make_request(
        headers={"Authorization": "Basic " + base64.b64encode(b"foo:wrong").decode("ascii")},
    )

    response = views.auth_view(request, _state(basic_auth_enabled=True), {})

    assert response.status_code == 401
    assert response.headers["www-authenticate"] == 'Basic realm=""'
    assert response.body == b"401 Unauthorized"


def test_auth_basic_without_credentials_returns_challenge(monkeypatch):
    request = _make_request()

    response = views.auth_view(request, _state(basic_auth_enabled=True), {})

    assert response.status_code == 401
    assert response.headers["www-authenticate"] == 'Basic realm=""'
    assert "set-cookie" not in response.headers


def test_auth_get_redirects_to_login_form(monkeypatch):
    request = _make_request(params={"came_from": "/dashboard"})

    response = views.auth_view(request, _state(), dict(request.params))

    assert isinstance(response, RedirectResponse)
    location = urlsplit(response.headers["location"])
    assert location.path == "/login"
    assert parse_qs(location.query) == {"came_from": ["/dashboard"]}


def test_auth_get_without_target_redirects_to_bare_login(monkeypatch):
    response = views.auth_view(_make_request(), _state(), {})

    assert isinstance(response, RedirectResponse)
    assert response.headers["location"] == "http://localhost:6543/login"


def test_auth_basic_credentials_rejects_malformed_header():
    for header in ("Basic invalid", "Basic " + base64.b64encode(b"foo").decode("ascii"), "Bearer token"):
        request = _make_request(headers={"Authorization": header})
        assert views.basic_credentials(request) is None


def test_login_came_from_uses_referer_query():
    request = _make_request(
        headers={"Referer": "https://patzilla.example.org/login?came_from=%2Fdashboard%3Fview%3D1"}
    )

    assert views.login_came_from(request, {}, _enabled()) == "/dashboard?view=1"


def test_login_came_from_ignores_malformed_referer():
    request = _make_request(headers={"Referer": "http://[::1"})

    assert views.login_came_from(request, {}, _enabled()) == "/"


def test_start_password_session_survives_audit_failure(monkeypatch, caplog):
    user = Mock(userid="u1")
    monkeypatch.setattr(views, "create_session", Mock(return_value=("session-token", Mock())))
    set_cookie = Mock()
    monkeypatch.setattr(views, "set_session_cookie", set_cookie)
    history = Mock()
    history.return_value.save.side_effect = RuntimeError("audit unavailable")
    monkeypatch.setattr(views, "UserHistory", history)
    response = Response()

    result = views.start_password_session(_make_request(), user, AuthSettings(), response)

    assert result is response
    set_cookie.assert_called_once()
    assert "Failed to record password login in user history" in caplog.text


def test_logout_view_survives_audit_failure(monkeypatch, caplog):
    request = _make_request(cookies={"patzilla_session": "token"})
    user = Mock(is_authenticated=True, userid="u1")
    revoke = Mock()
    clear = Mock()
    monkeypatch.setattr(views, "revoke_session", revoke)
    monkeypatch.setattr(views, "clear_session_cookie", clear)
    history = Mock()
    history.return_value.save.side_effect = RuntimeError("audit unavailable")
    monkeypatch.setattr(views, "UserHistory", history)

    response = views.logout_view(request, _state(), user)

    assert isinstance(response, RedirectResponse)
    assert response.headers["location"] == "http://localhost:6543/login"
    revoke.assert_called_once_with("token")
    clear.assert_called_once()
    assert "Failed to record logout in user history" in caplog.text


def test_auth_basic_session_failure_returns_503(monkeypatch):
    user = Mock(userid="u1")
    monkeypatch.setattr(views, "authenticate_password", Mock(return_value=(user, "ok")))
    monkeypatch.setattr(views, "start_password_session", Mock(return_value=None))
    request = _make_request(
        headers={"Authorization": "Basic " + base64.b64encode(b"foo:bar").decode("ascii")},
    )

    response = views.auth_view(request, _state(basic_auth_enabled=True), {})

    assert response.status_code == 503
    assert response.body == b"Sign-in failed. Please try again later."


def test_auth_non_form_post_redirects_to_login():
    request = _make_request(method="POST", post={}, params={"came_from": "/admin"})

    response = views.auth_view(request, _state(), dict(request.params))

    assert isinstance(response, RedirectResponse)
    query = parse_qs(urlsplit(response.headers["location"]).query)
    assert query["reason"] == ["login-failed"]
    assert query["came_from"] == ["/admin"]


def test_verify_post_handles_unexpected_consume_error(monkeypatch, caplog):
    monkeypatch.setattr(views, "is_same_site_request", lambda request, settings: True)
    monkeypatch.setattr(views, "consume_magic_link", Mock(side_effect=RuntimeError("database unavailable")))
    request = _make_request(method="POST", post={"token": "token"})

    result = views.auth_magic_verify(request, _Page(), _state(), {"token": "token"})

    assert result["valid"] is False
    assert result["error_code"] == "session-failed"
    assert "Consuming magic link failed" in caplog.text


def test_verify_post_handles_session_creation_error(monkeypatch, caplog):
    monkeypatch.setattr(views, "is_same_site_request", lambda request, settings: True)
    monkeypatch.setattr(views, "consume_magic_link", Mock(return_value=(Mock(userid="u1"), "/")))
    monkeypatch.setattr(views, "create_session", Mock(side_effect=RuntimeError("database unavailable")))
    request = _make_request(method="POST", post={"token": "token"})

    result = views.auth_magic_verify(request, _Page(), _state(), {"token": "token"})

    assert result["valid"] is False
    assert result["error_code"] == "session-failed"
    assert "Creating session after magic-link sign-in failed" in caplog.text


def test_verify_get_reports_disabled_magic_link():
    request = _make_request(params={"token": "token"})

    result = views.auth_magic_verify(request, _Page(), _state(magic_link_enabled=False), {"token": "token"})

    assert result["valid"] is False
    assert result["error_code"] == "magic-link-disabled"


def test_verify_get_reports_invalid_token(monkeypatch):
    monkeypatch.setattr(
        views, "inspect_magic_link_token", Mock(side_effect=InvalidTokenError("This sign-in link is invalid."))
    )
    request = _make_request(params={"token": "token"})

    result = views.auth_magic_verify(request, _Page(), _state(), {"token": "token"})

    assert result["valid"] is False
    assert result["error_code"] == "invalid-token"


def _enabled(**kwargs) -> AuthSettings:
    kwargs.setdefault("magic_link_enabled", True)
    kwargs.setdefault("public_base_url", "http://localhost:6543")
    return AuthSettings(**kwargs)
