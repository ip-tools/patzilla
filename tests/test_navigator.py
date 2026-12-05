import base64
import unittest
from urllib.parse import parse_qs, urlsplit

import mock
import pytest

from pyramid import testing
from pyramid.httpexceptions import HTTPFound

import patzilla.navigator.views as navigator_views
from patzilla.navigator.views import auth_view, navigator_standalone
from patzilla.util.web.identity.service import identity_auth_handler, identity_pwhash_handler
from tests.util.test_magic_link import _make_request


class TestNavigatorStandalone:

    def setup_method(self):
        self.config = testing.setUp()

    def teardown_method(self):
        testing.tearDown()

    def test_navigator_standalone(self):
        request = testing.DummyRequest()
        info = navigator_standalone(request)
        assert type(info) is dict

    @mock.patch("patzilla.util.web.identity.service.set_session_cookie")
    @mock.patch("patzilla.util.web.identity.service.create_session")
    @mock.patch("patzilla.util.web.identity.service.User")
    @mock.patch("patzilla.util.web.identity.service.UserHistory")
    def test_identity_auth_success(self, user_history_mock, user_mock, create_session_mock, set_session_cookie_mock):
        request = testing.DummyRequest(json={"username": "foo", "password": "bar"})

        user_data = {
            'userid': '12345',
            'username': 'foo',
            'fullname': 'foo bar',
            'tags': 'tag1,tag2',
            'modules': 'mod1,mod2',
        }
        user_data_mock = mock.Mock(**user_data)
        user_data_mock.check_password.return_value = True

        user_results_mock = mock.Mock()
        user_results_mock.first.return_value = user_data_mock
        user_mock.objects.return_value = user_results_mock

        create_session_mock.return_value = ("session-token", mock.Mock())

        response = identity_auth_handler(request)

        assert response == user_data
        create_session_mock.assert_called_once()
        assert create_session_mock.call_args.kwargs["user"] is user_data_mock
        set_session_cookie_mock.assert_called_once()
        assert set_session_cookie_mock.call_args.args[1] == "session-token"

    @mock.patch("patzilla.util.web.identity.service.create_session")
    @mock.patch("patzilla.util.web.identity.service.User")
    @mock.patch("patzilla.util.web.identity.service.UserHistory")
    def test_identity_auth_session_failure(self, user_history_mock, user_mock, create_session_mock):
        request = testing.DummyRequest(json={"username": "foo", "password": "bar"})
        request.errors = mock.Mock()  # ty: ignore[unresolved-attribute]

        user_data_mock = mock.Mock()
        user_data_mock.check_password.return_value = True
        user_data_mock.is_active = True

        user_results_mock = mock.Mock()
        user_results_mock.first.return_value = user_data_mock
        user_mock.objects.return_value = user_results_mock
        create_session_mock.side_effect = RuntimeError("database unavailable")

        response = identity_auth_handler(request)

        assert response is None
        assert request.errors.status == 503  # ty: ignore[unresolved-attribute]
        request.errors.add.assert_called_once_with(  # ty: ignore[unresolved-attribute]
            'identity subsystem', 'session-failed', 'Could not create session')
        user_history_mock.assert_not_called()
        assert request.response.headers.getall("Set-Cookie") == []

    @mock.patch("patzilla.util.web.identity.service.User")
    @mock.patch("patzilla.util.web.identity.service.UserHistory")
    def test_identity_auth_failure(self, user_history_mock, user_mock):

        request = testing.DummyRequest(json={"username": "foo", "password": "bar"})
        request.errors = mock.Mock()  # ty: ignore[unresolved-attribute]

        user_data_mock = mock.Mock()
        user_data_mock.check_password.return_value = False

        user_results_mock = mock.Mock()
        user_results_mock.first.return_value = user_data_mock
        user_mock.objects.return_value = user_results_mock

        response = identity_auth_handler(request)

        request.errors.add.assert_called_once_with('identity subsystem', 'authentication-failed', 'Authentication failed')  # ty: ignore[unresolved-attribute]

        assert response is None

    def test_identity_pwhash(self):
        request = testing.DummyRequest(matchdict={"password": "foobar"})
        pwhash = identity_pwhash_handler(request)
        assert '$p5k2$' in pwhash

    @pytest.mark.parametrize("payload",
                             [{}, {"username": None}, {"username": ""}, {"username": "foo"}],
                             ids=["empty-payload", "username-null", "username-empty", "password-missing"])
    def test_identity_auth_incomplete_credentials(self, payload):
        request = testing.DummyRequest(json=payload)
        request.errors = mock.Mock()  # ty: ignore[unresolved-attribute]
        response = identity_auth_handler(request)
        request.errors.add.assert_called_once_with('identity subsystem', 'authentication-failed', 'Incomplete credentials')  # ty: ignore[unresolved-attribute]
        assert response is None

    def test_identity_auth_invalid_payload(self):
        request = testing.DummyRequest(post={})
        request.errors = mock.Mock()  # ty: ignore[unresolved-attribute]
        response = identity_auth_handler(request)
        request.errors.add.assert_called_once_with('identity subsystem', 'authentication-failed', 'Incomplete credentials')  # ty: ignore[unresolved-attribute]
        assert response is None


def _mock_password_session(monkeypatch, user):
    monkeypatch.setattr(
        navigator_views, "authenticate_password", mock.Mock(return_value=(user, "ok")))
    monkeypatch.setattr(
        navigator_views, "create_session", mock.Mock(return_value=("session-token", mock.Mock())))
    set_cookie = mock.Mock()
    monkeypatch.setattr(navigator_views, "set_session_cookie", set_cookie)
    history = mock.Mock()
    monkeypatch.setattr(navigator_views, "UserHistory", history)
    return set_cookie, history


def test_auth_form_login_success(monkeypatch):
    user = mock.Mock(userid="u1", username="foo")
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
        navigator_views, "authenticate_password", mock.Mock(return_value=(None, "login-failed")))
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
    user = mock.Mock(userid="u1", username="foo")
    monkeypatch.setattr(
        navigator_views, "authenticate_password", mock.Mock(return_value=(user, "ok")))
    monkeypatch.setattr(
        navigator_views, "create_session", mock.Mock(side_effect=RuntimeError("database unavailable")))
    request = _make_request(
        method="POST",
        post={"username": "foo", "password": "bar", "came_from": "/dashboard"},
    )

    response = auth_view(request)

    assert isinstance(response, HTTPFound)
    assert parse_qs(urlsplit(response.location).query)["reason"] == ["session-failed"]


def test_auth_basic_success_issues_session_cookie(monkeypatch):
    user = mock.Mock(userid="u1", username="foo")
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
        navigator_views, "authenticate_password", mock.Mock(return_value=(None, "login-failed")))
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


#@pytest.mark.forked
def test_navigator_app(app_environment):
    registry = app_environment["registry"]
    assert registry.app_flavor == "minimal"


#@pytest.mark.forked
def test_navigator_web(web_environment):
    registry = web_environment["registry"]
    assert registry.app_flavor == "web"
