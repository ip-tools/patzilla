import mock

import pytest
from pyramid import testing
from pyramid.config import Configurator
from webob import Request

from patzilla.util.web.identity.service import authenticate_password, identity_auth_handler, identity_pwhash_handler


@mock.patch("patzilla.util.web.identity.service.set_session_cookie")
@mock.patch("patzilla.util.web.identity.service.create_session")
@mock.patch("patzilla.util.web.identity.service.User")
@mock.patch("patzilla.util.web.identity.service.UserHistory")
def test_identity_auth_success(user_history_mock, user_mock, create_session_mock, set_session_cookie_mock):
    request = testing.DummyRequest(
        json={"username": "foo", "password": "bar"}, content_type="application/json"
    )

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


@mock.patch("patzilla.util.web.identity.service.set_session_cookie")
@mock.patch("patzilla.util.web.identity.service.create_session")
@mock.patch("patzilla.util.web.identity.service.User")
@mock.patch("patzilla.util.web.identity.service.UserHistory")
def test_identity_auth_survives_audit_failure(
    user_history_mock, user_mock, create_session_mock, set_session_cookie_mock, caplog
):
    request = testing.DummyRequest(
        json={"username": "foo", "password": "bar"}, content_type="application/json"
    )

    user_data_mock = mock.Mock(
        userid="12345", username="foo", fullname="foo bar", tags="tag1,tag2", modules="mod1,mod2"
    )
    user_data_mock.check_password.return_value = True
    user_results_mock = mock.Mock()
    user_results_mock.first.return_value = user_data_mock
    user_mock.objects.return_value = user_results_mock

    create_session_mock.return_value = ("session-token", mock.Mock())
    user_history_mock.return_value.save.side_effect = RuntimeError("audit unavailable")

    response = identity_auth_handler(request)

    assert response["userid"] == "12345"
    set_session_cookie_mock.assert_called_once()
    assert set_session_cookie_mock.call_args.args[1] == "session-token"
    assert "Failed to record password login in user history" in caplog.text


@mock.patch("patzilla.util.web.identity.service.create_session")
@mock.patch("patzilla.util.web.identity.service.User")
@mock.patch("patzilla.util.web.identity.service.UserHistory")
def test_identity_auth_session_failure(user_history_mock, user_mock, create_session_mock):
    request = testing.DummyRequest(
        json={"username": "foo", "password": "bar"}, content_type="application/json"
    )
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
def test_identity_auth_failure(user_history_mock, user_mock):

    request = testing.DummyRequest(
        json={"username": "foo", "password": "bar"}, content_type="application/json"
    )
    request.errors = mock.Mock()  # ty: ignore[unresolved-attribute]

    user_data_mock = mock.Mock()
    user_data_mock.check_password.return_value = False

    user_results_mock = mock.Mock()
    user_results_mock.first.return_value = user_data_mock
    user_mock.objects.return_value = user_results_mock

    response = identity_auth_handler(request)

    request.errors.add.assert_called_once_with('identity subsystem', 'authentication-failed', 'Authentication failed')  # ty: ignore[unresolved-attribute]

    assert response is None


def test_identity_pwhash():
    request = testing.DummyRequest(matchdict={"password": "foobar"})
    pwhash = identity_pwhash_handler(request)
    assert '$p5k2$' in pwhash


def test_identity_auth_rejects_non_json_content_type():
    config = Configurator(settings={})
    config.include("cornice")
    config.include("patzilla.util.web.identity.service")
    config.scan("patzilla.util.web.identity.service")
    app = config.make_wsgi_app()

    # A cross-site form can submit a JSON-shaped body as text/plain. Cornice must
    # reject it before the handler parses the payload and installs a session. A
    # request without a Content-Type header must be rejected as well, because
    # Cornice otherwise matches an empty content type.
    for content_type, body in (
        ("application/x-www-form-urlencoded", b"username=foo&password=bar"),
        ("text/plain", b'{"username":"foo","password":"bar","pad":"="}'),
        (None, b'{"username":"foo","password":"bar"}'),
    ):
        kwargs = {"method": "POST", "body": body}
        if content_type:
            kwargs["content_type"] = content_type
        request = Request.blank("/api/identity/auth", **kwargs)

        response = request.get_response(app)

        assert response.status_int == 415
        assert b"Content-Type" in response.body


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
    request = testing.DummyRequest(json=payload, content_type="application/json")
    request.errors = mock.Mock()  # ty: ignore[unresolved-attribute]
    response = identity_auth_handler(request)
    request.errors.add.assert_called_once_with('identity subsystem', 'authentication-failed', 'Incomplete credentials')  # ty: ignore[unresolved-attribute]
    assert response is None


def test_identity_auth_invalid_payload():
    request = testing.DummyRequest(post={}, content_type="application/json")
    request.errors = mock.Mock()  # ty: ignore[unresolved-attribute]
    response = identity_auth_handler(request)
    request.errors.add.assert_called_once_with('identity subsystem', 'authentication-failed', 'Incomplete credentials')  # ty: ignore[unresolved-attribute]
    assert response is None
