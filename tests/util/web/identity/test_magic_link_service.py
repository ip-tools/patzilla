from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from patzilla.util.web.identity.config import AuthSettings
from patzilla.util.web.identity.service import identity_magic_link_handler, _extract_request_payload, identity_logout_handler, identity_session_handler
import patzilla.util.web.identity.service as identity_service
from patzilla.util.web.identity.magic_link import InvalidEmailError, MagicLinkDisabledError, RateLimitExceededError, \
    MagicLinkError
from patzilla.util.web.identity.store import User
from tests.util.web.identity.test_magic_link_core import _make_request
from webob import Response


@pytest.mark.parametrize("outcome", ["renew", "invalid"])
@pytest.mark.parametrize("view_set_cookie", [False, True])
def test_attach_user_cookie_callbacks(monkeypatch, outcome, view_set_cookie):
    request = _make_request(cookies={"patzilla_session": "old-token"})
    callbacks = []
    request.add_response_callback = callbacks.append

    user, session = object(), object()
    result = (user, session, True) if outcome == "renew" else (None, None, False)
    monkeypatch.setattr(identity_service, "authenticate_session", Mock(return_value=result))
    monkeypatch.setattr(
        identity_service, "response_sets_session_cookie", Mock(return_value=view_set_cookie)
    )
    set_cookie = Mock()
    clear_cookie = Mock()
    monkeypatch.setattr(identity_service, "set_session_cookie", set_cookie)
    monkeypatch.setattr(identity_service, "clear_session_cookie", clear_cookie)

    identity_service.attach_user(SimpleNamespace(request=request))

    if outcome == "renew":
        assert request.user is user
        assert request.auth_session is session
    else:
        assert request.user.is_authenticated is False
        assert request.auth_session is None

    assert len(callbacks) == 1
    response = Response()
    callbacks[0](request, response)

    if view_set_cookie:
        set_cookie.assert_not_called()
        clear_cookie.assert_not_called()
    elif outcome == "renew":
        set_cookie.assert_called_once_with(
            response, "old-token", AuthSettings.from_registry(request.registry), request=request
        )
        clear_cookie.assert_not_called()
    else:
        clear_cookie.assert_called_once_with(
            response, AuthSettings.from_registry(request.registry), request=request
        )
        set_cookie.assert_not_called()


def test_attach_user_keeps_cookie_on_authentication_error(mongo_db, monkeypatch):
    request = _make_request(cookies={"patzilla_session": "old-token"})
    callbacks = []
    request.add_response_callback = callbacks.append
    monkeypatch.setattr(
        identity_service, "authenticate_session", Mock(side_effect=RuntimeError("database unavailable"))
    )

    identity_service.attach_user(SimpleNamespace(request=request))

    assert request.user.is_authenticated is False
    assert request.auth_session is None
    assert callbacks == []


def test_attach_user_unknown_proxy_user_is_anonymous(mongo_db):
    request = _make_request(
        headers={"X-User-Id": "unknown-user"},
        remote_addr="10.0.0.1",
    )
    request.registry.application_settings["auth"]["trusted_proxies"] = "10.0.0.1"

    identity_service.attach_user(SimpleNamespace(request=request))

    assert request.user.is_authenticated is False
    assert request.auth_session is None


def test_attach_user_trusted_proxy_skips_session_lookup(mongo_db, monkeypatch):
    user = User(username="proxy-user")
    user.save()
    request = _make_request(
        cookies={"patzilla_session": "old-token"},
        headers={"X-User-Id": user.userid},
        remote_addr="10.0.0.1",
    )
    request.registry.application_settings["auth"]["trusted_proxies"] = "10.0.0.1"
    authenticate = Mock(side_effect=AssertionError("must not validate the session twice"))
    monkeypatch.setattr(identity_service, "authenticate_session", authenticate)

    identity_service.attach_user(SimpleNamespace(request=request))

    assert request.user.userid == user.userid
    assert request.auth_session is None
    authenticate.assert_not_called()


def test_attach_user_ignores_untrusted_proxy_header(mongo_db):
    user = User(username="proxy-user")
    user.save()
    request = _make_request(
        headers={"X-User-Id": user.userid},
        remote_addr="203.0.113.50",
    )
    request.registry.application_settings["auth"]["trusted_proxies"] = "10.0.0.1"

    identity_service.attach_user(SimpleNamespace(request=request))

    assert request.user.is_authenticated is False
    assert request.auth_session is None


def test_attach_user_session_endpoint_ignores_proxy_header(mongo_db, monkeypatch):
    proxy_user = User(username="proxy-user")
    proxy_user.save()
    session_user = User(username="session-user")
    session_user.save()
    request = _make_request(
        path="/api/identity/session",
        cookies={"patzilla_session": "old-token"},
        headers={"X-User-Id": proxy_user.userid},
        remote_addr="10.0.0.1",
    )
    request.registry.application_settings["auth"]["trusted_proxies"] = "10.0.0.1"
    authenticate = Mock(return_value=(session_user, object(), False))
    monkeypatch.setattr(identity_service, "authenticate_session", authenticate)

    identity_service.attach_user(SimpleNamespace(request=request))

    assert request.user.userid == session_user.userid
    authenticate.assert_called_once_with("old-token", AuthSettings.from_registry(request.registry))


@pytest.mark.parametrize(
    ("error_type", "status"),
    [
        (InvalidEmailError, 400),
        (MagicLinkDisabledError, 403),
        (RateLimitExceededError, 429),
        (MagicLinkError, 503),
    ],
)
def test_magic_link_handler_maps_errors(monkeypatch, error_type, status):
    request = _make_request(
        content_type="application/json", json_body={"email": "***REDACTED_SECRET_ASSIGNMENT***"}
    )
    error = error_type("test failure")
    send = Mock(side_effect=error)
    monkeypatch.setattr(identity_service, "request_magic_link", send)

    assert identity_magic_link_handler(request) is None
    send.assert_called_once()
    assert request.errors.status == status
    assert request.errors.items == [("identity subsystem", error.code, error.message)]


def test_magic_link_handler_rejects_disabled_feature(monkeypatch):
    request = _make_request(
        content_type="application/json", json_body={"email": "***REDACTED_SECRET_ASSIGNMENT***"}
    )
    request.registry.application_settings["auth"]["magic_link_enabled"] = False
    send = Mock()
    monkeypatch.setattr(identity_service, "request_magic_link", send)

    assert identity_magic_link_handler(request) is None
    assert request.errors.status == 403
    assert request.errors.items[0][1] == MagicLinkDisabledError.code
    send.assert_not_called()


def test_extract_request_payload_form_and_invalid_json():
    form = SimpleNamespace(
        content_type="application/x-www-form-urlencoded",
        params={"email": "***REDACTED_SECRET_ASSIGNMENT***"},
    )
    assert _extract_request_payload(form) == {"email": "***REDACTED_SECRET_ASSIGNMENT***"}

    class InvalidJson:
        content_type = "application/json"
        params = {"email": "***REDACTED_SECRET_ASSIGNMENT***"}

        @property
        def json_body(self):
            raise ValueError("invalid JSON")

    assert _extract_request_payload(InvalidJson()) == {}

    fallback = SimpleNamespace(
        content_type="application/json",
        json_body=None,
        json={"email": "***REDACTED_SECRET_ASSIGNMENT***"},
    )
    assert _extract_request_payload(fallback) == {"email": "***REDACTED_SECRET_ASSIGNMENT***"}


@pytest.mark.parametrize(
    ("session", "user"),
    [
        (None, SimpleNamespace(is_authenticated=True, is_active=True)),
        (object(), None),
        (object(), SimpleNamespace(is_authenticated=False, is_active=True)),
        (object(), SimpleNamespace(is_authenticated=True, is_active=False)),
    ],
)
def test_identity_session_rejects_missing_or_inactive_session(session, user):
    request = SimpleNamespace(auth_session=session, user=user)

    assert identity_session_handler(request) == {"authenticated": False, "user": None}


def test_logout_clears_cookie_when_audit_fails(monkeypatch):
    request = _make_request(cookies={"patzilla_session": "token"})
    request.user = SimpleNamespace(is_authenticated=True, userid="user-id")
    revoke = Mock()
    clear = Mock()
    monkeypatch.setattr(identity_service, "revoke_session", revoke)
    monkeypatch.setattr(identity_service, "clear_session_cookie", clear)
    monkeypatch.setattr(
        identity_service.UserHistory, "save", Mock(side_effect=RuntimeError("audit unavailable"))
    )

    assert identity_logout_handler(request) == {"status": "ok"}
    revoke.assert_called_once_with("token")
    clear.assert_called_once_with(
        request.response, AuthSettings.from_registry(request.registry), request=request
    )


def test_logout_does_not_clear_cookie_when_revocation_fails(monkeypatch):
    request = _make_request(cookies={"patzilla_session": "token"})
    clear = Mock()
    monkeypatch.setattr(
        identity_service, "revoke_session", Mock(side_effect=RuntimeError("database unavailable"))
    )
    monkeypatch.setattr(identity_service, "clear_session_cookie", clear)

    with pytest.raises(RuntimeError, match="database unavailable"):
        identity_logout_handler(request)
    clear.assert_not_called()
