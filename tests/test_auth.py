import base64
from unittest.mock import Mock
from urllib.parse import parse_qs, urlsplit

from pyramid.httpexceptions import HTTPFound

import patzilla.navigator.views as navigator_views
from patzilla.navigator.views import auth_view
from tests.util.test_magic_link import _make_request


def _mock_password_session(monkeypatch, user):
    monkeypatch.setattr(
        navigator_views, "authenticate_password", Mock(return_value=(user, "ok")))
    monkeypatch.setattr(
        navigator_views, "create_session", Mock(return_value=("session-token", Mock())))
    set_cookie = Mock()
    monkeypatch.setattr(navigator_views, "set_session_cookie", set_cookie)
    history = Mock()
    monkeypatch.setattr(navigator_views, "UserHistory", history)
    return set_cookie, history


def test_auth_form_login_success(monkeypatch):
    user = Mock(userid="u1", username="foo")
    set_cookie, history = _mock_password_session(monkeypatch, user)
    request = _make_request(
        method="POST",
        post={"username": "foo", "password": "bar", "came_from": "/dashboard"},
    )

    response = auth_view(request)

    assert isinstance(response, HTTPFound)
    assert response.location == "/dashboard"
    set_cookie.assert_called_once()
    assert set_cookie.call_args.args[1] == "session-token"
    history.assert_called_once_with(userid="u1", action="login")


def test_auth_form_login_failure_redirects_to_login(monkeypatch):
    monkeypatch.setattr(
        navigator_views, "authenticate_password", Mock(return_value=(None, "login-failed")))
    request = _make_request(
        method="POST",
        post={"username": "foo", "password": "wrong", "came_from": "/admin"},
    )

    response = auth_view(request)

    assert isinstance(response, HTTPFound)
    location = urlsplit(response.location)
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
        navigator_views, "authenticate_password", Mock(return_value=(user, "ok")))
    monkeypatch.setattr(
        navigator_views, "create_session", Mock(side_effect=RuntimeError("database unavailable")))
    request = _make_request(
        method="POST",
        post={"username": "foo", "password": "bar", "came_from": "/dashboard"},
    )

    response = auth_view(request)

    assert isinstance(response, HTTPFound)
    assert parse_qs(urlsplit(response.location).query)["reason"] == ["session-failed"]


def test_auth_basic_success_issues_session_cookie(monkeypatch):
    user = Mock(userid="u1", username="foo")
    set_cookie, _ = _mock_password_session(monkeypatch, user)
    request = _make_request(
        headers={"Authorization": "Basic " + base64.b64encode(b"foo:bar").decode("ascii")},
    )
    request.registry.application_settings["auth"]["basic_auth_enabled"] = True

    response = auth_view(request)

    assert response.status_code == 200
    assert "location.reload" in response.text
    set_cookie.assert_called_once()


def test_auth_basic_failure_returns_challenge(monkeypatch):
    monkeypatch.setattr(
        navigator_views, "authenticate_password", Mock(return_value=(None, "login-failed")))
    request = _make_request(
        headers={"Authorization": "Basic " + base64.b64encode(b"foo:wrong").decode("ascii")},
    )
    request.registry.application_settings["auth"]["basic_auth_enabled"] = True

    response = auth_view(request)

    assert response.status_code == 401
    assert response.headers["WWW-Authenticate"] == 'Basic realm=""'
    assert response.text == "401 Unauthorized"


def test_auth_basic_without_credentials_returns_challenge(monkeypatch):
    request = _make_request()
    request.registry.application_settings["auth"]["basic_auth_enabled"] = True

    response = auth_view(request)

    assert response.status_code == 401
    assert response.headers["WWW-Authenticate"] == 'Basic realm=""'
    assert "Set-Cookie" not in response.headers


def test_auth_get_redirects_to_login_form(monkeypatch):
    request = _make_request(params={"came_from": "/dashboard"})

    response = auth_view(request)

    assert isinstance(response, HTTPFound)
    location = urlsplit(response.location)
    assert location.path == "/login"
    assert parse_qs(location.query) == {"came_from": ["/dashboard"]}


def test_auth_get_without_target_redirects_to_bare_login(monkeypatch):
    response = auth_view(_make_request())

    assert isinstance(response, HTTPFound)
    assert response.location == "/login"


def test_auth_basic_credentials_rejects_malformed_header():
    for header in ("Basic invalid", "Basic " + base64.b64encode(b"foo").decode("ascii"), "Bearer token"):
        request = _make_request(headers={"Authorization": header})
        assert navigator_views._basic_credentials(request) is None
