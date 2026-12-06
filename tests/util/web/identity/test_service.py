from unittest import mock

import pytest
from starlette.requests import Request
from starlette.responses import Response

from patzilla.access.generic.exceptions import ServiceError
from patzilla.util.web.identity.config import AuthSettings
from patzilla.util.web.identity.service import (
    authenticate_password,
    identity_auth_handler,
    identity_pwhash_handler,
)


def _make_request(content_type="application/json", body=b'{"username": "foo", "password": "bar"}'):
    headers = {"content-type": content_type} if content_type else {}
    scope = {
        "type": "http",
        "http_version": "1.1",
        "method": "POST",
        "path": "/api/identity/auth",
        "root_path": "",
        "scheme": "http",
        "query_string": b"",
        "headers": [(key.encode(), value.encode()) for key, value in headers.items()],
        "client": ("127.0.0.1", 12345),
        "server": ("patzilla.example.org", 80),
    }

    async def receive():
        return {"type": "http.request", "body": body, "more_body": False}

    return Request(scope, receive)


@mock.patch("patzilla.util.web.identity.service.set_session_cookie")
@mock.patch("patzilla.util.web.identity.service.create_session")
@mock.patch("patzilla.util.web.identity.service.User")
@mock.patch("patzilla.util.web.identity.service.UserHistory")
def test_identity_auth_success(user_history_mock, user_mock, create_session_mock, set_session_cookie_mock):
    request = _make_request()
    response = Response()

    user_data = {
        'userid': '12345',
        'username': 'foo',
        'fullname': 'foo bar',
        'tags': 'tag1,tag2',
        'modules': 'mod1,mod2',
    }
    user_data_mock = mock.Mock(**user_data)  # ty: ignore[invalid-argument-type, unused-ignore-comment, unused-ignore-comment]
    user_data_mock.check_password.return_value = True

    user_results_mock = mock.Mock()
    user_results_mock.first.return_value = user_data_mock
    user_mock.objects.return_value = user_results_mock

    create_session_mock.return_value = ("session-token", mock.Mock())

    payload = identity_auth_handler(request, response, AuthSettings(), {"username": "foo", "password": "bar"})

    assert payload == user_data
    create_session_mock.assert_called_once()
    assert create_session_mock.call_args.kwargs["user"] is user_data_mock
    set_session_cookie_mock.assert_called_once()
    assert set_session_cookie_mock.call_args.args[1] == "session-token"


@mock.patch("patzilla.util.web.identity.service.set_session_cookie")
@mock.patch("patzilla.util.web.identity.service.create_session")
@mock.patch("patzilla.util.web.identity.service.User")
@mock.patch("patzilla.util.web.identity.service.UserHistory")
def test_identity_auth_survives_audit_failure(
    user_history_mock, user_mock, create_session_mock, set_session_cookie_mock, caplog
):
    request = _make_request()
    response = Response()

    user_data_mock = mock.Mock(
        userid="12345", username="foo", fullname="foo bar", tags="tag1,tag2", modules="mod1,mod2"
    )
    user_data_mock.check_password.return_value = True
    user_results_mock = mock.Mock()
    user_results_mock.first.return_value = user_data_mock
    user_mock.objects.return_value = user_results_mock

    create_session_mock.return_value = ("session-token", mock.Mock())
    user_history_mock.return_value.save.side_effect = RuntimeError("audit unavailable")

    payload = identity_auth_handler(request, response, AuthSettings(), {"username": "foo", "password": "bar"})

    assert payload["userid"] == "12345"
    set_session_cookie_mock.assert_called_once()
    assert set_session_cookie_mock.call_args.args[1] == "session-token"
    assert "Failed to record password login in user history" in caplog.text


@mock.patch("patzilla.util.web.identity.service.create_session")
@mock.patch("patzilla.util.web.identity.service.User")
@mock.patch("patzilla.util.web.identity.service.UserHistory")
def test_identity_auth_session_failure(user_history_mock, user_mock, create_session_mock):
    request = _make_request()
    response = Response()

    user_data_mock = mock.Mock()
    user_data_mock.check_password.return_value = True
    user_data_mock.is_active = True

    user_results_mock = mock.Mock()
    user_results_mock.first.return_value = user_data_mock
    user_mock.objects.return_value = user_results_mock
    create_session_mock.side_effect = RuntimeError("database unavailable")

    with pytest.raises(ServiceError) as excinfo:
        identity_auth_handler(request, response, AuthSettings(), {"username": "foo", "password": "bar"})

    assert excinfo.value.status_code == 503
    assert excinfo.value.errors == [
        {"location": "identity subsystem", "name": "session-failed", "description": "Could not create session"}
    ]
    user_history_mock.assert_not_called()
    assert response.headers.getlist("set-cookie") == []


@mock.patch("patzilla.util.web.identity.service.User")
@mock.patch("patzilla.util.web.identity.service.UserHistory")
def test_identity_auth_failure(user_history_mock, user_mock):
    request = _make_request()
    response = Response()

    user_data_mock = mock.Mock()
    user_data_mock.check_password.return_value = False

    user_results_mock = mock.Mock()
    user_results_mock.first.return_value = user_data_mock
    user_mock.objects.return_value = user_results_mock

    with pytest.raises(ServiceError) as excinfo:
        identity_auth_handler(request, response, AuthSettings(), {"username": "foo", "password": "bar"})

    assert excinfo.value.errors == [
        {"location": "identity subsystem", "name": "authentication-failed", "description": "Authentication failed"}
    ]


def test_identity_pwhash():
    pwhash = identity_pwhash_handler("foobar")
    assert '$p5k2$' in pwhash


@pytest.mark.parametrize("content_type", ["application/x-www-form-urlencoded", "text/plain", None])
def test_identity_auth_rejects_non_json_content_type(content_type):
    # A cross-site form can submit a JSON-shaped body as text/plain. Reject it before
    # the handler parses the payload and installs a session. A request without a
    # Content-Type header must be rejected as well.
    request = _make_request(content_type=content_type, body=b'{"username":"foo","password":"bar","pad":"="}')
    response = Response()

    with pytest.raises(ServiceError) as excinfo:
        identity_auth_handler(request, response, AuthSettings(), {"username": "foo", "password": "bar"})

    assert excinfo.value.status_code == 415
    assert "Content-Type" in str(excinfo.value)


@pytest.mark.parametrize(
    ("username", "password"),
    [
        (None, "secret-password"),
        (123, "secret-password"),
        ("user@example.org", None),
        ("user@example.org", 123),
        ("", "secret-password"),
        ("   ", "secret-password"),
        ("user@example.org", ""),
    ],
)
def test_authenticate_password_rejects_invalid_input(username, password):
    assert authenticate_password(username, password) == (None, "login-failed")


@pytest.mark.parametrize("payload",
                         [{}, {"username": None}, {"username": ""}, {"username": "foo"}],
                         ids=["empty-payload", "username-null", "username-empty", "password-missing"])
def test_identity_auth_incomplete_credentials(payload):
    request = _make_request()
    response = Response()

    with pytest.raises(ServiceError) as excinfo:
        identity_auth_handler(request, response, AuthSettings(), payload)

    assert excinfo.value.errors == [
        {"location": "identity subsystem", "name": "authentication-failed", "description": "Incomplete credentials"}
    ]
