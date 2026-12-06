# -*- coding: utf-8 -*-
# (c) 2026 Andreas Motl <andreas.motl@ip-tools.org>
# ty: ignore[unresolved-attribute,invalid-argument-type]
"""
Unit and integration tests for email magic-link authentication and server-side sessions.

Uses an ephemeral MongoDB container and isolated databases for MongoEngine tests.
"""
from __future__ import annotations

import datetime
import asyncio
import json as json_module
from types import SimpleNamespace
from typing import Any
from unittest.mock import Mock
from urllib.parse import parse_qs, urlencode, urlsplit

import pytest
from starlette.requests import Request
from starlette.responses import RedirectResponse, Response

import patzilla.util.web.identity.views as views
from patzilla.access.generic.exceptions import ServiceError
from patzilla.util.web.identity.config import AuthSettings
import patzilla.util.web.identity.magic_link as magic_link_module
from patzilla.util.web.identity.magic_link import (
    ConsumedTokenError,
    ExpiredTokenError,
    InvalidEmailError,
    InvalidTokenError,
    MagicLinkDisabledError,
    AmbiguousAccountError,
    MagicLinkError,
    MagicLinkMail,
    RateLimitExceededError,
    SignupDisabledError,
    UserDisabledError,
    build_verify_url,
    consume_magic_link,
    get_client_ip,
    inspect_magic_link_token,
    is_same_site_request,
    normalize_email,
    to_local_path,
    request_magic_link,
    resolve_base_url,
    sanitize_redirect_url,
    send_magic_link_email,
)
from patzilla.util.web.identity.service import (
    get_payload,
    identity_auth_handler,
    identity_logout_handler,
    identity_magic_link_handler,
    identity_session_handler,
)
from patzilla.util.web.identity.session import (
    authenticate_session,
    create_session,
    generate_token,
    hash_token,
    response_sets_session_cookie,
    revoke_all_user_sessions,
    revoke_session,
    set_session_cookie,
)
from patzilla.util.web.identity.store import (
    MagicLinkToken,
    User,
    UserHistory,
    UserSession,
    utcnow,
)
from patzilla.web.auth import resolve_user


def _enabled(**kwargs) -> AuthSettings:
    """Settings with magic-link sign-in enabled and a public base URL, the production precondition."""
    kwargs.setdefault("magic_link_enabled", True)
    kwargs.setdefault("public_base_url", "http://localhost:6543")
    return AuthSettings(**kwargs)


# ------------------------------------------
#   Configuration tests
# ------------------------------------------
def test_auth_settings_defaults():
    settings = AuthSettings()
    assert settings.magic_link_enabled is False
    assert settings.magic_link_allow_signup is True
    assert settings.magic_link_ttl_seconds == 900
    assert settings.session_ttl_seconds == 14 * 24 * 60 * 60
    assert settings.session_renewal_threshold_seconds == 7 * 24 * 60 * 60
    assert settings.session_cookie_name == "patzilla_session"
    assert settings.session_cookie_samesite == "Lax"
    assert settings.basic_auth_enabled is False


def test_auth_settings_from_mapping():
    settings = AuthSettings.from_mapping({
        "magic_link_enabled": "false",
        "magic_link_allow_signup": "no",
        "magic_link_ttl_seconds": "600",
        "magic_link_default_tags": "beta, self-registered",
        "session_ttl_seconds": "3600",
        "session_cookie_secure": "true",
        "session_cookie_samesite": "InvalidValue",
        "basic_auth_enabled": "true",
        "public_base_url": "https://patzilla.example.org/",
    })
    assert settings.magic_link_enabled is False
    assert settings.magic_link_allow_signup is False
    assert settings.magic_link_ttl_seconds == 600
    assert settings.magic_link_default_tags == ("beta", "self-registered")
    assert settings.session_ttl_seconds == 3600
    assert settings.session_cookie_secure is True
    assert settings.session_cookie_samesite == "Lax"
    assert settings.basic_auth_enabled is True
    assert settings.public_base_url == "https://patzilla.example.org"


# ------------------------------------------
#   Validation & URL helper tests
# ------------------------------------------
@pytest.mark.parametrize(
    "raw, expected",
    [
        ("Alice@Example.ORG", "alice@example.org"),
        ("  bob+patents@sub.domain.de  ", "bob+patents@sub.domain.de"),
    ],
)
def test_normalize_email_valid(raw, expected):
    assert normalize_email(raw) == expected


@pytest.mark.parametrize(
    "raw",
    [None, "", "   ", "not-an-email", "a@localhost", "a b@example.org", "@example.org", "a@" + "x" * 255 + ".com"],
)
def test_normalize_email_invalid(raw):
    with pytest.raises(InvalidEmailError):
        normalize_email(raw)


@pytest.mark.parametrize(
    "came_from, expected",
    [
        (None, "/"),
        ("", "/"),
        ("/navigator/?query=wind", "/navigator/?query=wind"),
        ("https://evil.example/phish", "/"),
        ("//evil.example/phish", "/"),
        ("/\\evil.example", "/"),
        ("javascript:alert(1)", "/"),
        ("/ok\r\nSet-Cookie: evil=1", "/"),
    ],
)
def test_sanitize_redirect_url(came_from, expected):
    assert sanitize_redirect_url(came_from) == expected


def test_token_generation_and_hashing():
    token1 = generate_token()
    token2 = generate_token()
    assert token1 != token2
    assert len(token1) >= 32
    digest = hash_token(token1)
    assert digest != token1
    assert len(digest) == 64
    assert hash_token(token1) == digest


# ------------------------------------------
#   Magic-link workflow tests
# ------------------------------------------
def test_request_and_consume_magic_link_provisions_new_user(mongo_db):
    settings = _enabled()
    sent_emails = []

    def fake_send(**kwargs):
        sent_emails.append(kwargs)
        return True

    result = request_magic_link(
        email="New.User@Example.ORG",
        settings=settings,
        base_url="https://patzilla.example.org",
        came_from="/navigator/?query=solar",
        request_ip="203.0.113.10",
        send_mail_fn=fake_send,
    )

    # User is NOT created on request (spam protection).
    assert User.objects.count() == 0
    assert MagicLinkToken.objects.count() == 1
    assert result.delivered is True
    assert len(sent_emails) == 1

    # Extract raw token from emailed URL and confirm DB stores only SHA-256 hash.
    raw_token = parse_qs(urlsplit(result.verify_url).query)["token"][0]
    stored_token = MagicLinkToken.objects.first()
    assert stored_token.token_hash == hash_token(raw_token)
    assert stored_token.token_hash != raw_token
    assert stored_token.consumed_at is None

    # GET inspection is read-only (protects against email link scanners).
    inspected1 = inspect_magic_link_token(raw_token)
    inspected2 = inspect_magic_link_token(raw_token)
    assert inspected1.email == "new.user@example.org"
    assert inspected2.consumed_at is None

    # POST consumption provisions a verified User and marks token consumed.
    user, redirect_url = consume_magic_link(raw_token, settings)
    assert redirect_url == "/navigator/?query=solar"
    assert user.email == "new.user@example.org"
    assert user.username == "new.user@example.org"
    assert user.email_verified is True
    assert user.email_verified_at is not None
    assert user.last_login_at is not None
    assert user.is_active is True
    assert "self-registered" in user.tags
    assert User.objects.count() == 1
    # The login is recorded by the view, after the session exists, see `record_login`.
    assert [h.action for h in UserHistory.objects] == ["user-created"]

    # Replay must fail (single-use).
    with pytest.raises(ConsumedTokenError):
        consume_magic_link(raw_token, settings)


def test_consume_magic_link_existing_legacy_user(mongo_db):
    settings = _enabled()
    legacy_user = User(
        username="existing@example.org",
        fullname="Existing User",
        tags=["trial"],
        modules=["analytics"],
    )
    legacy_user.save()

    result = request_magic_link(
        email="existing@example.org",
        settings=settings,
        base_url="http://localhost:6543",
        send_mail_fn=lambda **kwargs: True,
    )
    raw_token = parse_qs(urlsplit(result.verify_url).query)["token"][0]

    user, redirect_url = consume_magic_link(raw_token, settings)
    assert user.userid == legacy_user.userid
    assert user.email == "existing@example.org"
    assert user.email_verified is True
    assert redirect_url == "/"
    assert User.objects.count() == 1


def test_consume_magic_link_expired_and_invalid_tokens(mongo_db):
    settings = _enabled()

    with pytest.raises(InvalidTokenError):
        consume_magic_link("nonexistent-token", settings)

    raw_token = generate_token()
    MagicLinkToken(
        token_hash=hash_token(raw_token),
        email="expired@example.org",
        expires_at=utcnow() - datetime.timedelta(seconds=5),
    ).save()

    with pytest.raises(ExpiredTokenError):
        inspect_magic_link_token(raw_token)

    with pytest.raises(ExpiredTokenError):
        consume_magic_link(raw_token, settings)


def test_consume_magic_link_blocks_disabled_user(mongo_db):
    settings = _enabled()
    User(
        username="locked@example.org",
        email="locked@example.org",
        tags=["login:disabled"],
    ).save()

    result = request_magic_link(
        email="locked@example.org",
        settings=settings,
        base_url="http://localhost:6543",
        send_mail_fn=lambda **kwargs: True,
    )
    raw_token = parse_qs(urlsplit(result.verify_url).query)["token"][0]

    with pytest.raises(UserDisabledError):
        consume_magic_link(raw_token, settings)


def test_consume_magic_link_respects_allow_signup_false(mongo_db):
    settings = _enabled(magic_link_allow_signup=False)
    result = request_magic_link(
        email="stranger@example.org",
        settings=settings,
        base_url="http://localhost:6543",
        send_mail_fn=lambda **kwargs: True,
    )
    raw_token = parse_qs(urlsplit(result.verify_url).query)["token"][0]

    with pytest.raises(SignupDisabledError):
        consume_magic_link(raw_token, settings)


def test_request_magic_link_rate_limit(mongo_db):
    settings = _enabled(magic_link_rate_limit_count=2, magic_link_rate_limit_window_seconds=900)

    for _ in range(2):
        request_magic_link(
            email="burst@example.org",
            settings=settings,
            base_url="http://localhost:6543",
            send_mail_fn=lambda **kwargs: True,
        )

    with pytest.raises(RateLimitExceededError):
        request_magic_link(
            email="burst@example.org",
            settings=settings,
            base_url="http://localhost:6543",
            send_mail_fn=lambda **kwargs: True,
        )


def test_request_magic_link_when_disabled(mongo_db):
    settings = AuthSettings(magic_link_enabled=False)
    with pytest.raises(MagicLinkDisabledError):
        request_magic_link(
            email="user@example.org",
            settings=settings,
            base_url="http://localhost:6543",
            send_mail_fn=lambda **kwargs: True,
        )

    with pytest.raises(MagicLinkDisabledError):
        consume_magic_link("some-token", settings)


def test_send_magic_link_email_logs_in_dev_when_smtp_unconfigured(caplog):
    settings = _enabled(log_magic_link_in_dev=True)
    verify_url = build_verify_url("dev-token", "http://localhost:6543")
    with caplog.at_level("WARNING"):
        delivered = send_magic_link_email(
            email="dev@example.org",
            verify_url=verify_url,
            ttl_minutes=15,
            mail=MagicLinkMail(development_mode=True),
            settings=settings,
        )
    assert delivered is False
    assert verify_url in caplog.text


# ------------------------------------------
#   Session & cookie tests
# ------------------------------------------
def test_session_lifecycle_renewal_and_revocation(mongo_db):
    settings = _enabled(
        session_ttl_seconds=14 * 24 * 60 * 60,
        session_renewal_threshold_seconds=7 * 24 * 60 * 60,
    )
    user = User(username="alice@example.org", email="alice@example.org", email_verified=True)
    user.save()

    raw_token, session = create_session(user, settings, ip_address="198.51.100.5", user_agent="pytest")
    assert session.session_hash == hash_token(raw_token)
    assert session.session_hash != raw_token

    # Fresh session: valid, no renewal needed.
    auth_user, auth_session, renewed = authenticate_session(raw_token, settings)
    assert auth_user is not None and auth_user.userid == user.userid
    assert auth_session is not None
    assert renewed is False

    # Simulate session nearing expiry (< 7 days remaining): triggers sliding renewal.
    session.expires_at = utcnow() + datetime.timedelta(days=2)
    session.save()
    auth_user, auth_session, renewed = authenticate_session(raw_token, settings)
    assert auth_user is not None
    assert renewed is True
    session.reload()
    assert (session.expires_at - utcnow()).days >= 13

    # Revoke single session.
    assert revoke_session(raw_token) is True
    assert authenticate_session(raw_token, settings) == (None, None, False)

    # Revoke all sessions for user.
    t1, _ = create_session(user, settings)
    t2, _ = create_session(user, settings)
    assert revoke_all_user_sessions(user.userid) == 2
    assert authenticate_session(t1, settings) == (None, None, False)
    assert authenticate_session(t2, settings) == (None, None, False)


# ------------------------------------------
#   FastAPI request/view/service integration helpers
# ------------------------------------------
class _Page:
    """Capture the template context a view renders."""

    def render(self, template, context=None, status_code=200):
        return context or {}


def _state(**auth) -> SimpleNamespace:
    auth_settings = {
        "magic_link_enabled": True,
        "magic_link_allow_signup": True,
        "log_magic_link_in_dev": True,
        "public_base_url": "http://localhost:6543",
    }
    auth_settings.update(auth)
    return SimpleNamespace(
        application_settings={
            "ip_navigator": {"development_mode": True},
            "auth": auth_settings,
            "smtp": {"hostname": "{smtp_hostname}"},
        },
        settings={},
    )


def _make_post_request(**kwargs) -> Any:
    """A form submission as sent by a browser from the verification page on the public base URL."""
    headers = {"Origin": "http://localhost:6543", "Sec-Fetch-Site": "same-origin", **kwargs.pop("headers", {})}
    return _make_request(method="POST", headers=headers, **kwargs)


def _make_request(method="GET", path="/", headers=None, cookies=None, params=None, post=None, json=None,
                  json_body=None, content_type=None, remote_addr=None, client=None, scheme="http",
                  body=None) -> Any:
    if post is not None and params is None:
        params = post
    if json_body is not None and json is None:
        json = json_body
    if json is not None:
        body = json_module.dumps(json).encode()
        content_type = content_type or "application/json"
    elif body is None:
        body = b""

    raw_headers = [(key.lower().encode(), str(value).encode()) for key, value in (headers or {}).items()]
    if content_type:
        raw_headers.append((b"content-type", content_type.encode()))
    if cookies:
        raw_headers.append((b"cookie", "; ".join(f"{key}={value}" for key, value in cookies.items()).encode()))

    if remote_addr:
        client = (remote_addr, 12345)
    scope = {
        "type": "http",
        "http_version": "1.1",
        "method": method,
        "path": path,
        "root_path": "",
        "scheme": scheme,
        "query_string": urlencode(params or {}).encode(),
        "headers": raw_headers,
        "client": client or ("127.0.0.1", 12345),
        "server": ("patzilla.example.org", 80),
    }

    async def receive():
        return {"type": "http.request", "body": body, "more_body": False}

    request = Request(scope, receive)
    request.params = dict(params or {})
    return request


def test_resolve_base_url_never_trusts_host_header():
    request = _make_request(headers={"Host": "attacker.example.org"})

    with pytest.raises(MagicLinkError) as excinfo:
        resolve_base_url(request, AuthSettings())
    assert excinfo.value.code == "base-url-not-configured"

    settings = AuthSettings(public_base_url="https://patzilla.example.org")
    assert resolve_base_url(request, settings) == "https://patzilla.example.org"


def test_get_client_ip_honors_forwarded_for_only_from_trusted_proxies():
    assert get_client_ip(None) is None

    def make(peer, forwarded=None):
        request = _make_request(headers={"X-Forwarded-For": forwarded} if forwarded else {})
        request.remote_addr = peer
        return request

    # Untrusted peer: a client-supplied header is ignored.
    assert get_client_ip(make("203.0.113.50", "1.1.1.1"), trusted_proxies=()) == "203.0.113.50"

    # Trusted proxy: the right-most address that is not a proxy is the client, spoofed entries are ignored.
    request = make("10.0.0.1", "1.1.1.1, 198.51.100.4")
    assert get_client_ip(request, trusted_proxies=("10.0.0.1",)) == "198.51.100.4"
    request = make("10.0.0.1", "1.1.1.1, 198.51.100.4, 10.0.0.9")
    assert get_client_ip(request, trusted_proxies=("10.0.0.1", "10.0.0.9")) == "198.51.100.4"


@pytest.mark.parametrize(("headers", "same_site"), [
    # Positive evidence of the same origin is required.
    ({"Origin": "https://patzilla.example.org"}, True),
    ({"Sec-Fetch-Site": "same-origin"}, True),
    ({"Origin": "https://patzilla.example.org", "Sec-Fetch-Site": "same-origin"}, True),
    # Missing evidence, neither header was sent.
    ({}, False),
    # Cross-site and same-site (sibling domain) requests, also user-typed navigations.
    ({"Sec-Fetch-Site": "cross-site"}, False),
    ({"Sec-Fetch-Site": "same-site"}, False),
    ({"Sec-Fetch-Site": "none"}, False),
    ({"Sec-Fetch-Site": ""}, False),
    ({"Origin": "https://evil.example.org"}, False),
    # Malformed origins.
    ({"Origin": "null"}, False),
    ({"Origin": ""}, False),
    ({"Origin": "https://patzilla.example.org/path"}, False),
    ({"Origin": "https://patzilla.example.org?x=1"}, False),
    ({"Origin": "https://patzilla.example.org/"}, False),
    ({"Origin": "patzilla.example.org"}, False),
    ({"Origin": "http://[::1"}, False),
    # Contradicting headers, either one rejects.
    ({"Origin": "https://evil.example.org", "Sec-Fetch-Site": "same-origin"}, False),
    ({"Origin": "https://patzilla.example.org", "Sec-Fetch-Site": "cross-site"}, False),
])
def test_is_same_site_request_requires_evidence_of_own_origin(headers, same_site):
    settings = AuthSettings(public_base_url="https://patzilla.example.org")
    assert is_same_site_request(_make_request(headers=headers), settings) is same_site


@pytest.mark.parametrize("base_url", ["", "patzilla.example.org", "ftp://patzilla.example.org", "https://"])
def test_is_same_site_request_fails_closed_without_usable_base_url(base_url):
    request = _make_request(headers={"Origin": "https://patzilla.example.org", "Sec-Fetch-Site": "same-origin"})
    assert is_same_site_request(request, AuthSettings(public_base_url=base_url)) is False


@pytest.mark.parametrize(("base_url", "origin", "same_site"), [
    ("https://patzilla.example.org:443", "https://PATZILLA.example.org", True),
    ("http://patzilla.example.org", "http://patzilla.example.org:80", True),
    ("https://patzilla.example.org", "https://patzilla.example.org:8443", False),
    ("https://patzilla.example.org:8443", "https://patzilla.example.org:8443", True),
    ("https://patzilla.example.org", "http://patzilla.example.org:443", False),
    ("https://patzilla.example.org", "https://patzilla.example.org:invalid", False),
    ("https://patzilla.example.org", "https://user@patzilla.example.org", False),
])
def test_is_same_site_request_compares_effective_origins(base_url, origin, same_site):
    request = _make_request(headers={"Origin": origin})
    assert is_same_site_request(request, AuthSettings(public_base_url=base_url)) is same_site


def test_development_mode_flag_is_parsed_as_boolean():
    def development_mode(value):
        return MagicLinkMail.from_settings({"ip_navigator": {"development_mode": value}}).development_mode

    assert development_mode("false") is False
    assert development_mode("true") is True

    # Malformed configuration must not break magic-link delivery.
    assert MagicLinkMail.from_settings({"ip_navigator": None}).development_mode is False


def test_response_sets_session_cookie_detects_view_changes():
    settings = _enabled()
    response = Response()
    assert response_sets_session_cookie(response, settings) is False
    set_session_cookie(response, "token-value", settings)
    assert response_sets_session_cookie(response, settings) is True


def test_magic_link_record_is_kept_for_complete_rate_limit_window(mongo_db):
    settings = _enabled(magic_link_ttl_seconds=60, magic_link_rate_limit_window_seconds=900)
    request_magic_link(
        email="window@example.org",
        settings=settings,
        base_url="http://localhost:6543",
        send_mail_fn=lambda **kwargs: True,
    )
    token = MagicLinkToken.objects.first()
    assert token.email == "window@example.org"
    assert token.purge_at is not None
    assert (token.purge_at - token.created_at).total_seconds() == pytest.approx(900)


def test_resolve_user_cookie_and_trusted_proxy_identity(mongo_db, monkeypatch):
    settings = _enabled(trusted_proxies=("10.0.0.1",))
    cookie_user = User(username="cookie@example.org", email="cookie@example.org", email_verified=True)
    cookie_user.save()
    nginx_user = User(username="nginx@example.org", email="nginx@example.org")
    nginx_user.save()

    raw_session, _ = create_session(cookie_user, settings)

    # 1. A trusted proxy identity takes precedence and skips cookie validation,
    #    because nginx-auth already performed the single session lookup.
    req1 = _make_request(
        cookies={settings.session_cookie_name: raw_session},
        headers={"X-User-Id": nginx_user.userid},
        remote_addr="10.0.0.1",
    )
    authenticate = Mock(side_effect=AssertionError("cookie must not be validated twice"))
    monkeypatch.setattr("patzilla.web.auth.authenticate_session", authenticate)

    user, auth_session, headers = resolve_user(req1, settings)

    assert user.userid == nginx_user.userid
    assert auth_session is None
    assert headers == []
    authenticate.assert_not_called()

    monkeypatch.undo()

    # 2. Without a trusted proxy header, the native session cookie is validated.
    req2 = _make_request(cookies={settings.session_cookie_name: raw_session})
    user, auth_session, _ = resolve_user(req2, settings)
    assert user.userid == cookie_user.userid
    assert auth_session is not None

    # 3. A proxy header from an untrusted peer is ignored.
    req3 = _make_request(
        headers={"X-User-Id": nginx_user.userid},
        remote_addr="203.0.113.50",
    )
    user, auth_session, _ = resolve_user(req3, settings)
    assert user.is_authenticated is False
    assert auth_session is None

    # 4. Anonymous placeholder when neither is present.
    req4 = _make_request()
    user, auth_session, _ = resolve_user(req4, settings)
    assert user.is_authenticated is False


def test_identity_api_and_verify_views_end_to_end(mongo_db):
    settings = _enabled()
    state = _state()
    page = _Page()

    # 1. Request magic link via API (neutral response).
    req_ml = _make_request(
        content_type="application/json",
        json_body={"email": "founder@example.org", "came_from": "/navigator/"},
    )
    resp_ml = identity_magic_link_handler(
        req_ml, state, {}, settings, {"email": "founder@example.org", "came_from": "/navigator/"})
    assert resp_ml["status"] == "ok"
    assert MagicLinkToken.objects.count() == 1

    # Capture raw token by creating a controlled link for verify view test.
    captured = {}
    res = request_magic_link(
        email="founder2@example.org",
        settings=settings,
        base_url="http://localhost:6543",
        came_from="/navigator/?query=battery",
        send_mail_fn=lambda **kw: captured.update(kw) or True,
    )
    raw_token = parse_qs(urlsplit(res.verify_url).query)["token"][0]

    # 2. GET /auth/magic/verify renders confirmation without consuming token.
    req_get = _make_request(params={"token": raw_token})
    ctx_get = views.auth_magic_verify(req_get, page, state, {"token": raw_token})
    assert ctx_get["valid"] is True
    assert ctx_get["email"] == "founder2@example.org"

    # 3. POST /auth/magic/verify consumes token, sets HttpOnly cookie, redirects.
    req_post = _make_post_request(post={"token": raw_token})
    resp_post = views.auth_magic_verify(req_post, page, state, {"token": raw_token})
    assert isinstance(resp_post, RedirectResponse)
    assert resp_post.status_code == 302
    assert resp_post.headers["location"] == "/navigator/?query=battery"
    set_cookie_header = " ".join(resp_post.headers.getlist("set-cookie"))
    assert "patzilla_session=" in set_cookie_header
    assert "HttpOnly" in set_cookie_header
    # The login is recorded after the session was created.
    assert UserHistory.objects.order_by("-id").first().action == "magic-link-login"

    # Extract session cookie value and verify /api/identity/session.
    cookie_val = set_cookie_header.split("patzilla_session=", 1)[1].split(";", 1)[0]
    req_sess = _make_request(cookies={"patzilla_session": cookie_val})
    session_user, auth_session, _ = resolve_user(req_sess, settings)
    req_sess.scope["auth_session"] = auth_session
    sess_payload = identity_session_handler(req_sess, session_user)
    assert sess_payload["authenticated"] is True
    assert sess_payload["user"]["email"] == "founder2@example.org"
    assert "password" not in sess_payload["user"]
    assert "billing" not in sess_payload["user"]

    # 4. Second POST with same token returns error context (single-use).
    req_replay = _make_post_request(post={"token": raw_token})
    ctx_replay = views.auth_magic_verify(req_replay, page, state, {"token": raw_token})
    assert ctx_replay["valid"] is False
    assert ctx_replay["error_code"] == "consumed-token"

    # 5. Logout revokes session.
    req_logout = _make_request(cookies={"patzilla_session": cookie_val})
    logout_payload = identity_logout_handler(req_logout, Response(), session_user, settings)
    assert logout_payload["status"] == "ok"
    assert authenticate_session(cookie_val, settings) == (None, None, False)

    # 6. Browser /logout revokes a separate active session and clears its cookie.
    browser_token, _ = create_session(session_user, settings)
    browser_user, browser_session, _ = authenticate_session(browser_token, settings)
    assert browser_user is not None and browser_user.userid == session_user.userid
    assert browser_session is not None
    req_logout_view = _make_request(cookies={settings.session_cookie_name: browser_token})
    resp_logout_view = views.logout_view(req_logout_view, state, browser_user)
    assert isinstance(resp_logout_view, RedirectResponse)
    assert resp_logout_view.status_code == 302
    assert resp_logout_view.headers["location"] == "http://localhost:6543/login"
    assert authenticate_session(browser_token, settings) == (None, None, False)
    session_cookie_headers = [
        header for header in resp_logout_view.headers.getlist("set-cookie")
        if header.startswith(f"{settings.session_cookie_name}=")
    ]
    assert len(session_cookie_headers) == 1
    attributes = {part.strip().lower() for part in session_cookie_headers[0].split(";")[1:]}
    assert "max-age=0" in attributes
    assert "path=/" in attributes

    # 7. Login page exposes magic_link_enabled and sanitizes came_from.
    req_login = _make_request(params={"came_from": "https://evil.example"})
    ctx_login = views.login_view(req_login, page, state, came_from="https://evil.example")
    assert ctx_login["magic_link_enabled"] is True
    assert ctx_login["came_from"] == ""


def test_password_sign_in_rejects_inactive_account(mongo_db):
    user = User(username="suspended@example.org", email="suspended@example.org", status="suspended",
                password=User.crypt500("secret-password"))
    user.save()

    request = _make_request(content_type="application/json",
                            json={"username": "suspended@example.org", "password": "secret-password"})
    with pytest.raises(ServiceError) as excinfo:
        identity_auth_handler(request, Response(), _enabled(),
                              {"username": "suspended@example.org", "password": "secret-password"})
    assert excinfo.value.errors[0]["name"] == "authentication-failed"


def test_password_sign_in_creates_revocable_session(mongo_db):
    # Password sign-in uses the same server-side session model as magic links.
    settings = _enabled()
    user = User(
        username="password@example.org",
        email="password@example.org",
        email_verified=True,
        password=User.crypt500("secret-password"),
    )
    user.save()

    request = _make_request(
        content_type="application/json",
        json={"username": "password@example.org", "password": "secret-password"},
    )
    response = Response()
    payload = identity_auth_handler(
        request, response, _enabled(), {"username": "password@example.org", "password": "secret-password"})

    assert payload["userid"] == user.userid
    headers = response.headers.getlist("set-cookie")
    session_headers = [header for header in headers if header.startswith("patzilla_session=")]
    assert len(session_headers) == 1
    raw_token = session_headers[0].split(";", 1)[0].split("=", 1)[1]
    assert raw_token

    # The cookie maps to a valid server-side session.
    auth_user, auth_session, _ = authenticate_session(raw_token, settings)
    assert auth_user is not None and auth_user.userid == user.userid
    assert auth_session is not None and auth_session.userid == user.userid

    # The session can be revoked server-side.
    assert revoke_session(raw_token) is True
    assert authenticate_session(raw_token, settings) == (None, None, False)

    assert UserHistory.objects.order_by("-id").first().action == "login"


def _request_and_extract_token(email: str) -> str:
    res = request_magic_link(
        email=email,
        settings=_enabled(),
        base_url="http://localhost:6543",
        send_mail_fn=lambda **kw: True,
    )
    return parse_qs(urlsplit(res.verify_url).query)["token"][0]


def test_magic_link_signup_creates_session_when_creation_audit_fails(mongo_db, monkeypatch, caplog):
    save_history = UserHistory.save

    def save(doc, *args, **kwargs):
        if doc.action == "user-created":
            raise RuntimeError("Audit write failed")
        return save_history(doc, *args, **kwargs)

    monkeypatch.setattr(UserHistory, "save", save)
    token = _request_and_extract_token("signup@example.org")
    request = _make_post_request(post={"token": token})

    response = views.auth_magic_verify(request, _Page(), _state(), {"token": token})

    assert isinstance(response, RedirectResponse)
    assert response_sets_session_cookie(response, _enabled())
    user, = User.objects
    session, = UserSession.objects
    assert session.userid == user.userid
    assert user.email == "signup@example.org"
    with pytest.raises(ConsumedTokenError):
        inspect_magic_link_token(token)
    assert "Failed to record magic-link signup in user history" in caplog.text


def test_legacy_username_does_not_override_explicit_email(mongo_db):
    # The legacy record uses the mailbox as username, but has another verified email.
    legacy = User(username="shared@example.org", email="other@example.org", fullname="Legacy")
    legacy.save()
    owner = User(username="owner@example.org", email="shared@example.org", fullname="Owner")
    owner.save()

    user, _ = consume_magic_link(_request_and_extract_token("shared@example.org"), _enabled())
    assert user.userid == owner.userid


def test_duplicate_explicit_email_is_rejected(mongo_db):
    User(username="first@example.org", email="dup@example.org").save()
    User(username="second@example.org", email="dup@example.org").save()

    with pytest.raises(AmbiguousAccountError):
        consume_magic_link(_request_and_extract_token("dup@example.org"), _enabled())


def test_rejected_reservation_is_removed_again(mongo_db, monkeypatch):
    settings = _enabled(magic_link_rate_limit_count=2, magic_link_rate_limit_window_seconds=900)
    for _ in range(2):
        request_magic_link(email="quota@example.org", settings=settings, base_url="http://localhost:6543",
                           send_mail_fn=lambda **kwargs: True)

    # Let the precheck pass, as if another request had not yet stored its reservation. The reserved count
    # then decides, so the rejected request must remove its own record again.
    original = magic_link_module.is_rate_limited

    def precheck_passes(*args, **kwargs):
        if kwargs.get("reserved"):
            return original(*args, **kwargs)
        return False

    monkeypatch.setattr(magic_link_module, "is_rate_limited", precheck_passes)

    def must_not_send(**kwargs):
        raise AssertionError("no mail for a rejected request")

    with pytest.raises(RateLimitExceededError):
        request_magic_link(email="quota@example.org", settings=settings, base_url="http://localhost:6543",
                           send_mail_fn=must_not_send)

    # The two admitted records stay, the rejected reservation is gone.
    assert MagicLinkToken.objects.count() == 2


def test_delivery_failure_is_reported_as_magic_link_error(mongo_db):
    def failing_sender(**kwargs):
        raise RuntimeError("connection refused")

    with pytest.raises(MagicLinkError) as excinfo:
        request_magic_link(email="smtp@example.org", settings=_enabled(),
                           base_url="http://localhost:6543", send_mail_fn=failing_sender)
    assert excinfo.value.code == "email-delivery-failed"


def test_session_cookie_settings_are_validated():
    with pytest.raises(ValueError):
        AuthSettings.from_mapping({"session_cookie_samesite": "None", "session_cookie_secure": "false"})
    assert AuthSettings.from_mapping({"session_cookie_samesite": "None", "session_cookie_secure": "true"}).session_cookie_samesite == "None"

    # Renewal threshold derived from a short lifetime, and inconsistent pairs are rejected.
    assert AuthSettings.from_mapping({"session_ttl_seconds": "3600"}).session_renewal_threshold_seconds == 1800
    with pytest.raises(ValueError):
        AuthSettings.from_mapping({"session_ttl_seconds": "3600", "session_renewal_threshold_seconds": "7200"})


def test_to_local_path_converts_same_origin_urls_only():
    settings = AuthSettings(public_base_url="https://patzilla.example.org")
    request = _make_request()
    request.application_url = "https://patzilla.example.org"

    assert to_local_path("https://patzilla.example.org/navigator/?query=battery", request, settings) == \
        "/navigator/?query=battery"
    assert to_local_path("/navigator/", request, settings) == "/navigator/"
    foreign = "https://evil.example/navigator/"
    assert to_local_path(foreign, request, settings) == foreign
    assert sanitize_redirect_url(to_local_path("http://[::1", request, settings)) == "/"


@pytest.mark.parametrize("base_url", [
    "patzilla.example.org",
    "https://:6543",
    "https://example.org:invalid",
    "https://user:password@example.org",
    "https://exam ple.org",
    "https://example.org/patzilla?lang=en",
    "https://example.org/patzilla#signin",
    "https://example.org/patzilla?",
    "https://example.org/patzilla#",
])
def test_base_url_rejects_invalid_urls(base_url):
    request = _make_request()
    with pytest.raises(MagicLinkError) as excinfo:
        resolve_base_url(request, _enabled(public_base_url=base_url))
    assert excinfo.value.code == "base-url-invalid"


def test_verify_url_keeps_public_base_url_path_prefix():
    base_url = resolve_base_url(_make_request(), _enabled(public_base_url="https://example.org/patzilla/"))
    assert build_verify_url("dev-token", base_url) == "https://example.org/patzilla/auth/magic/verify?token=dev-token"


def test_renewal_threshold_must_be_below_lifetime():
    with pytest.raises(ValueError):
        AuthSettings.from_mapping({"session_ttl_seconds": "3600", "session_renewal_threshold_seconds": "3600"})
    assert AuthSettings.from_mapping({"session_ttl_seconds": "3600",
                                      "session_renewal_threshold_seconds": "0"}).session_renewal_threshold_seconds == 0


@pytest.mark.parametrize("prefixed_settings", [False, True])
@pytest.mark.parametrize("auth, expected", [
    ({"public_base_url": "https://example.org"}, False),
    ({"magic_link_enabled": "false", "public_base_url": "https://example.org"}, False),
    ({"magic_link_enabled": "true"}, False),
    ({"magic_link_enabled": "true", "public_base_url": "/patzilla"}, False),
    ({"magic_link_enabled": "true", "public_base_url": "https://example.org/patzilla?"}, False),
    ({"magic_link_enabled": "true", "public_base_url": " https://example.org/patzilla/ "}, True),
])
def test_login_only_advertises_configured_magic_link(prefixed_settings, auth, expected):
    request = _make_request()
    if prefixed_settings:
        state = SimpleNamespace(settings={f"auth.{key}": value for key, value in auth.items()})
    else:
        state = SimpleNamespace(application_settings={"auth": auth}, settings={})
    assert views.login_view(request, _Page(), state)["magic_link_enabled"] is expected


def test_non_object_json_body_yields_empty_payload():
    request = _make_request(content_type="application/json", json_body=[], params={"email": "a@example.org"})
    assert asyncio.run(get_payload(request)) == {}


def test_expired_tokens_still_count_toward_rate_limit(mongo_db, monkeypatch):
    # Keep purge_at ahead of MongoDB's real clock while advancing the test clock.
    clock = [utcnow() + datetime.timedelta(days=2)]
    monkeypatch.setattr(
        "patzilla.util.web.identity.magic_link.utcnow",
        lambda: clock[0],
    )
    settings = _enabled(
        magic_link_ttl_seconds=60,
        magic_link_rate_limit_count=5,
        magic_link_rate_limit_window_seconds=900,
        log_magic_link_in_dev=True,
    )

    def request_link():
        return request_magic_link(
            email="test@example.org",
            settings=settings,
            base_url="http://localhost:6543",
            send_mail_fn=lambda **kwargs: True,
        )

    results = [request_link() for _ in range(5)]
    clock[0] += datetime.timedelta(seconds=61)

    raw_token = parse_qs(urlsplit(results[0].verify_url).query)["token"][0]
    with pytest.raises(ExpiredTokenError):
        inspect_magic_link_token(raw_token)

    with pytest.raises(RateLimitExceededError):
        request_link()

    clock[0] += datetime.timedelta(seconds=840)
    request_link()  # The rate-limit window has ended.


def test_send_magic_link_email_uses_configured_smtp(monkeypatch):
    calls = []

    class FakeEmailMessage:
        def __init__(self, smtp_settings, email_settings):
            calls.append(("init", smtp_settings, email_settings))

        def add_recipient(self, email):
            calls.append(("recipient", email))

        def send(self, **kwargs):
            calls.append(("send", kwargs))

    monkeypatch.setattr(magic_link_module, "EmailMessage", FakeEmailMessage)
    mail = MagicLinkMail(
        smtp={"hostname": "smtp.example.org"},
        addressbook={},
        content={},
        productname="Example",
        development_mode=True,
    )
    verify_url = "https://example.org/auth/magic/verify?token=test-token"

    delivered = send_magic_link_email(
        email="test@example.org",
        verify_url=verify_url,
        ttl_minutes=15,
        mail=mail,
        settings=_enabled(),
    )

    assert delivered is True
    assert calls[0][1] == {"hostname": "smtp.example.org"}
    assert "{{ message }}" in calls[0][2]["content"]["body"]
    assert calls[1] == ("recipient", "test@example.org")
    assert calls[2] == (
        "send",
        {"subject": "Sign in to Example", "message": verify_url},
    )


def test_unconfigured_smtp_does_not_log_link_in_production(caplog):
    mail = MagicLinkMail(development_mode=False)
    verify_url = "https://example.org/auth/magic/verify?token=test-token"

    with pytest.raises(MagicLinkError) as excinfo:
        send_magic_link_email(
            email="test@example.org",
            verify_url=verify_url,
            ttl_minutes=15,
            mail=mail,
            settings=_enabled(log_magic_link_in_dev=True),
        )

    assert excinfo.value.code == "email-not-configured"
    assert verify_url not in caplog.text


def test_rate_limit_applies_across_email_addresses_for_one_ip(mongo_db):
    settings = _enabled(magic_link_rate_limit_count=1)
    sent = []

    def sender(**kwargs):
        sent.append(kwargs)
        return True

    for index in range(3):
        request_magic_link(
            email=f"user{index}@example.org",
            settings=settings,
            base_url="http://localhost:6543",
            request_ip="192.0.2.1",
            send_mail_fn=sender,
        )

    with pytest.raises(RateLimitExceededError):
        request_magic_link(
            email="test@example.org",
            settings=settings,
            base_url="http://localhost:6543",
            request_ip="192.0.2.1",
            send_mail_fn=sender,
        )

    assert len(sent) == 3
    assert MagicLinkToken.objects.count() == 3


def test_sender_magic_link_error_preserves_reservation(mongo_db):
    error = MagicLinkError("SMTP unavailable", code="email-not-configured")

    def sender(**kwargs):
        raise error

    with pytest.raises(MagicLinkError) as excinfo:
        request_magic_link(
            email="test@example.org",
            settings=_enabled(),
            base_url="http://localhost:6543",
            send_mail_fn=sender,
        )

    assert excinfo.value is error
    assert MagicLinkToken.objects.count() == 1


@pytest.mark.parametrize("token", [None, "", 123])
def test_missing_or_non_string_tokens_are_rejected(token):
    with pytest.raises(InvalidTokenError):
        inspect_magic_link_token(token)

    with pytest.raises(InvalidTokenError):
        consume_magic_link(token, _enabled())


def test_inspection_rejects_unknown_token(mongo_db):
    with pytest.raises(InvalidTokenError):
        inspect_magic_link_token("unknown-token")


@pytest.mark.parametrize("collision", ["active", "disabled", "missing"])
def test_signup_collision_reresolves_account(mongo_db, monkeypatch, collision):
    email = "test@example.org"
    token = _request_and_extract_token(email)

    # Simulate an account created after the first lookup but before signup.
    # For "missing", the username collides but its explicit email differs.
    existing = User(
        username=email,
        email="missing@example.org" if collision == "missing" else email,
        status="suspended" if collision == "disabled" else "active",
    )
    existing.save()

    original_find = magic_link_module.find_unique_user_by_email
    lookups = []

    def find_after_race(address):
        lookups.append(address)
        if len(lookups) == 1:
            return None
        return original_find(address)

    monkeypatch.setattr(
        magic_link_module, "find_unique_user_by_email", find_after_race
    )

    if collision == "active":
        user, redirect = consume_magic_link(token, _enabled())
        assert user.userid == existing.userid
        assert redirect == "/"
    else:
        error = (
            UserDisabledError
            if collision == "disabled"
            else magic_link_module.NotUniqueError
        )
        with pytest.raises(error):
            consume_magic_link(token, _enabled())

    assert len(lookups) == 2
    assert MagicLinkToken.objects.get(
        token_hash=hash_token(token)
    ).consumed_at is not None


def test_find_user_by_email_returns_match_or_none(mongo_db):
    user = User(username="test@example.org", email="test@example.org")
    user.save()

    match = magic_link_module.find_user_by_email("test@example.org")
    assert match is not None
    assert match.userid == user.userid
    assert magic_link_module.find_user_by_email("missing@example.org") is None


def test_record_login_ignores_audit_failure(monkeypatch, caplog):
    def fail_history(**kwargs):
        raise RuntimeError("audit unavailable")

    monkeypatch.setattr(magic_link_module, "UserHistory", fail_history)

    magic_link_module.record_login(SimpleNamespace(userid="user-1"))

    assert "Failed to record magic-link login in user history" in caplog.text


def test_request_magic_link_ignores_request_audit_failure(mongo_db, monkeypatch, caplog):
    user = User(username="audit@example.org", email="audit@example.org")
    user.save()
    monkeypatch.setattr(
        magic_link_module.UserHistory, "save", Mock(side_effect=RuntimeError("audit unavailable"))
    )

    result = request_magic_link(
        email="audit@example.org",
        settings=_enabled(),
        base_url="http://localhost:6543",
        send_mail_fn=lambda **kwargs: True,
    )

    assert result.delivered is True
    assert MagicLinkToken.objects.count() == 1
    assert "Failed to record magic-link request in user history" in caplog.text


def test_verify_rejects_cross_site_post_before_consuming(monkeypatch):

    request = _make_request(method="POST", post={"token": "***REDACTED_SECRET_ASSIGNMENT***"})

    monkeypatch.setattr(views, "is_same_site_request", lambda request, settings: False)

    def unexpected_consume(*args, **kwargs):
        pytest.fail("A rejected request must not consume the token")

    monkeypatch.setattr(views, "consume_magic_link", unexpected_consume)

    result = views.auth_magic_verify(request, _Page(), _state(), {"token": "***REDACTED_SECRET_ASSIGNMENT***"})

    assert result["valid"] is False
    assert result["error_code"] == "cross-site-request"


@pytest.mark.parametrize("headers", [
    {},
    {"Origin": "https://evil.example.org", "Sec-Fetch-Site": "cross-site"},
    {"Origin": "null"},
    {"Origin": "http://localhost:6543", "Sec-Fetch-Site": "cross-site"},
    {"Sec-Fetch-Site": "same-site"},
])
def test_verify_rejected_post_keeps_token_and_creates_no_session(mongo_db, headers):
    token = _request_and_extract_token("victim@example.org")
    request = _make_request(method="POST", headers=headers, post={"token": token})

    result = views.auth_magic_verify(request, _Page(), _state(), {"token": token})

    assert not isinstance(result, RedirectResponse)
    assert result["valid"] is False
    assert result["error_code"] == "cross-site-request"
    assert UserSession.objects.count() == 0
    assert User.objects.count() == 0
    # The token is still unused, the legitimate verification from the confirmation page works.
    assert inspect_magic_link_token(token).email == "victim@example.org"
    response = views.auth_magic_verify(
        _make_post_request(post={"token": token}), _Page(), _state(), {"token": token})
    assert isinstance(response, RedirectResponse)
    assert UserSession.objects.count() == 1


def test_verify_get_does_not_consume_token(mongo_db):
    token = _request_and_extract_token("reader@example.org")
    request = _make_request(params={"token": token})

    result = views.auth_magic_verify(request, _Page(), _state(), {"token": token})

    assert result["valid"] is True
    assert UserSession.objects.count() == 0
    assert inspect_magic_link_token(token).email == "reader@example.org"
