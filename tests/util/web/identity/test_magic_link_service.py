# ty: ignore[invalid-argument-type]
import asyncio
from types import SimpleNamespace
from unittest.mock import ANY, Mock

import pytest
from starlette.requests import Request
from starlette.responses import Response

from patzilla.access.generic.exceptions import ServiceError
from patzilla.util.web.identity.config import AuthSettings
from patzilla.util.web.identity.magic_link import (
    InvalidEmailError,
    MagicLinkDisabledError,
    MagicLinkError,
    RateLimitExceededError,
)
import patzilla.util.web.identity.service as identity_service
from patzilla.util.web.identity.service import (
    get_payload,
    identity_logout_handler,
    identity_magic_link_handler,
    identity_session_handler,
)
from patzilla.util.web.identity.store import User
import patzilla.web.auth as auth_module


def _make_request(path="/api/identity/magic-link", method="POST", headers=None, cookies=None, query=None, body=b"",
                  client=None):
    raw_headers = [(key.lower().encode(), str(value).encode()) for key, value in (headers or {}).items()]
    if cookies:
        raw_headers.append((b"cookie", "; ".join(f"{key}={value}" for key, value in cookies.items()).encode()))
    scope = {
        "type": "http",
        "http_version": "1.1",
        "method": method,
        "path": path,
        "root_path": "",
        "scheme": "http",
        "query_string": (query or "").encode(),
        "headers": raw_headers,
        "client": client or ("127.0.0.1", 12345),
        "server": ("patzilla.example.org", 80),
    }

    async def receive():
        return {"type": "http.request", "body": body, "more_body": False}

    return Request(scope, receive)


def _settings(**kwargs) -> AuthSettings:
    kwargs.setdefault("magic_link_enabled", True)
    kwargs.setdefault("public_base_url", "http://localhost:6543")
    return AuthSettings(**kwargs)


def _state() -> SimpleNamespace:
    return SimpleNamespace(application_settings={
        "ip_navigator": {"development_mode": True},
        "auth": {
            "magic_link_enabled": True,
            "magic_link_allow_signup": True,
            "log_magic_link_in_dev": True,
            "public_base_url": "http://localhost:6543",
        },
        "smtp": {"hostname": "{smtp_hostname}"},
    })


@pytest.mark.parametrize("outcome", ["renew", "invalid"])
def test_resolve_user_cookie_callbacks(monkeypatch, outcome):
    settings = _settings()
    request = _make_request(cookies={settings.session_cookie_name: "old-token"})

    user, session = object(), object()
    result = (user, session, True) if outcome == "renew" else (None, None, False)
    monkeypatch.setattr(auth_module, "authenticate_session", Mock(return_value=result))
    set_cookie = Mock(wraps=auth_module.set_session_cookie)
    clear_cookie = Mock(wraps=auth_module.clear_session_cookie)
    monkeypatch.setattr(auth_module, "set_session_cookie", set_cookie)
    monkeypatch.setattr(auth_module, "clear_session_cookie", clear_cookie)

    resolved_user, resolved_session, headers = auth_module.resolve_user(request, settings)

    if outcome == "renew":
        assert resolved_user is user
        assert resolved_session is session
        set_cookie.assert_called_once_with(ANY, "old-token", settings, request=request)
        clear_cookie.assert_not_called()
        assert len(headers) == 1
        assert headers[0][1].startswith(f"{settings.session_cookie_name}=old-token".encode())
    else:
        assert resolved_user.is_authenticated is False
        assert resolved_session is None
        clear_cookie.assert_called_once_with(ANY, settings, request=request)
        set_cookie.assert_not_called()
        assert len(headers) == 1
        assert headers[0][1].startswith(f"{settings.session_cookie_name}=".encode())


@pytest.mark.parametrize("view_set_cookie", [False, True])
def test_response_sets_session_cookie(view_set_cookie):
    headers = [(b"content-type", b"text/html")]
    if view_set_cookie:
        headers.append((b"set-cookie", b"patzilla_session=view-token; Path=/"))
    assert auth_module.response_sets_session_cookie(headers, "patzilla_session") is view_set_cookie


def test_resolve_user_keeps_cookie_on_authentication_error(monkeypatch):
    settings = _settings()
    request = _make_request(cookies={settings.session_cookie_name: "old-token"})
    monkeypatch.setattr(
        auth_module, "authenticate_session", Mock(side_effect=RuntimeError("database unavailable"))
    )
    clear_cookie = Mock()
    monkeypatch.setattr(auth_module, "clear_session_cookie", clear_cookie)

    user, session, headers = auth_module.resolve_user(request, settings)

    assert user.is_authenticated is False
    assert session is None
    assert headers == []
    clear_cookie.assert_not_called()


def test_resolve_user_unknown_proxy_user_is_anonymous(mongo_db):
    settings = _settings(trusted_proxies=("10.0.0.1",))
    request = _make_request(headers={"X-User-Id": "unknown-user"}, client=("10.0.0.1", 1234))

    user, session, headers = auth_module.resolve_user(request, settings)

    assert user.is_authenticated is False
    assert session is None
    assert headers == []


def test_resolve_user_trusted_proxy_skips_session_lookup(mongo_db, monkeypatch):
    user = User(username="proxy-user")
    user.save()
    settings = _settings(trusted_proxies=("10.0.0.1",))
    request = _make_request(
        cookies={settings.session_cookie_name: "old-token"},
        headers={"X-User-Id": user.userid},
        client=("10.0.0.1", 1234),
    )
    authenticate = Mock(side_effect=AssertionError("must not validate the session twice"))
    monkeypatch.setattr(auth_module, "authenticate_session", authenticate)

    resolved_user, session, headers = auth_module.resolve_user(request, settings)

    assert resolved_user.userid == user.userid
    assert session is None
    assert headers == []
    authenticate.assert_not_called()


def test_resolve_user_ignores_untrusted_proxy_header(mongo_db):
    user = User(username="proxy-user")
    user.save()
    settings = _settings(trusted_proxies=("10.0.0.1",))
    request = _make_request(headers={"X-User-Id": user.userid}, client=("203.0.113.50", 1234))

    resolved_user, session, headers = auth_module.resolve_user(request, settings)

    assert resolved_user.is_authenticated is False
    assert session is None


def test_resolve_user_session_endpoint_ignores_proxy_header(mongo_db, monkeypatch):
    proxy_user = User(username="proxy-user")
    proxy_user.save()
    session_user = User(username="session-user")
    session_user.save()
    settings = _settings(trusted_proxies=("10.0.0.1",))
    request = _make_request(
        path="/api/identity/session",
        cookies={settings.session_cookie_name: "old-token"},
        headers={"X-User-Id": proxy_user.userid},
        client=("10.0.0.1", 1234),
    )
    authenticate = Mock(return_value=(session_user, object(), False))
    monkeypatch.setattr(auth_module, "authenticate_session", authenticate)

    resolved_user, session, headers = auth_module.resolve_user(request, settings)

    assert resolved_user.userid == session_user.userid
    assert session is not None
    authenticate.assert_called_once_with("old-token", settings)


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
        headers={"content-type": "application/json"},
        body=b'{"email": "user@example.org"}',
    )
    error = error_type("test failure")
    send = Mock(side_effect=error)
    monkeypatch.setattr(identity_service, "request_magic_link", send)

    with pytest.raises(ServiceError) as excinfo:
        identity_magic_link_handler(
            request, _state(), {}, _settings(), {"email": "user@example.org"})

    assert excinfo.value.status_code == status
    assert excinfo.value.errors == [
        {"location": "identity subsystem", "name": error.code, "description": error.message}
    ]
    send.assert_called_once()


def test_magic_link_handler_rejects_disabled_feature(monkeypatch):
    request = _make_request(
        headers={"content-type": "application/json"},
        body=b'{"email": "user@example.org"}',
    )
    send = Mock()
    monkeypatch.setattr(identity_service, "request_magic_link", send)

    with pytest.raises(ServiceError) as excinfo:
        identity_magic_link_handler(
            request, _state(), {}, _settings(magic_link_enabled=False), {"email": "user@example.org"})

    assert excinfo.value.status_code == 403
    assert excinfo.value.errors[0]["name"] == MagicLinkDisabledError.code
    send.assert_not_called()


@pytest.mark.parametrize(("content_type", "body", "query", "expected"), [
    ("application/x-www-form-urlencoded", b"email=user%40example.org", "", {"email": "user@example.org"}),
    ("application/json", b"not-json", "", {}),
    ("application/json", b"[]", "", {}),
    ("text/plain", b"", "email=user%40example.org", {"email": "user@example.org"}),
])
def test_get_payload(content_type, body, query, expected):
    request = _make_request(
        headers={"content-type": content_type},
        query=query,
        body=body,
    )

    assert asyncio.run(get_payload(request)) == expected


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
    request = SimpleNamespace(scope={"auth_session": session})

    assert identity_session_handler(request, user) == {"authenticated": False, "user": None}


def test_identity_session_returns_public_profile():
    user = User(userid="user-id", username="user@example.org", email="user@example.org", password="secret")
    session = SimpleNamespace()
    request = SimpleNamespace(scope={"auth_session": session})

    payload = identity_session_handler(request, user)

    assert payload["authenticated"] is True
    assert payload["user"]["userid"] == "user-id"
    assert "password" not in payload["user"]


def test_logout_clears_cookie_when_audit_fails(monkeypatch):
    request = _make_request(cookies={"patzilla_session": "token"})
    response = Response()
    user = SimpleNamespace(is_authenticated=True, userid="user-id")
    settings = _settings()
    revoke = Mock()
    clear = Mock()
    monkeypatch.setattr(identity_service, "revoke_session", revoke)
    monkeypatch.setattr(identity_service, "clear_session_cookie", clear)
    monkeypatch.setattr(
        identity_service.UserHistory, "save", Mock(side_effect=RuntimeError("audit unavailable"))
    )

    assert identity_logout_handler(request, response, user, settings) == {"status": "ok"}
    revoke.assert_called_once_with("token")
    clear.assert_called_once_with(response, settings, request=request)


def test_logout_does_not_clear_cookie_when_revocation_fails(monkeypatch):
    request = _make_request(cookies={"patzilla_session": "token"})
    response = Response()
    user = SimpleNamespace(is_authenticated=False)
    settings = _settings()
    clear = Mock()
    monkeypatch.setattr(
        identity_service, "revoke_session", Mock(side_effect=RuntimeError("database unavailable"))
    )
    monkeypatch.setattr(identity_service, "clear_session_cookie", clear)

    with pytest.raises(RuntimeError, match="database unavailable"):
        identity_logout_handler(request, response, user, settings)
    clear.assert_not_called()
