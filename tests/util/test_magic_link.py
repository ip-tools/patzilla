# -*- coding: utf-8 -*-
# (c) 2026 Andreas Motl <andreas.motl@ip-tools.org>
"""
Unit and integration tests for email magic-link authentication and server-side sessions.

Uses a lightweight in-memory store for MongoEngine documents so the full test suite
runs deterministically without requiring a live MongoDB daemon.
"""
from __future__ import annotations

import datetime
from types import SimpleNamespace
from typing import Any
from urllib.parse import parse_qs, urlsplit

import pytest
from pyramid.httpexceptions import HTTPFound
from pyramid.registry import Registry
from pyramid.testing import DummyRequest
from webob import Response

from patzilla.navigator.views import auth_magic_verify, login_page, logout_view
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
    RateLimitExceededError,
    SignupDisabledError,
    UserDisabledError,
    _is_development_mode,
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
    attach_user,
    identity_logout_handler,
    identity_magic_link_handler,
    _extract_request_payload,
    identity_auth_handler,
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


def _enabled(**kwargs) -> AuthSettings:
    """Settings with magic-link sign-in enabled and a public base URL, the production precondition."""
    kwargs.setdefault("magic_link_enabled", True)
    kwargs.setdefault("public_base_url", "http://localhost:6543")
    return AuthSettings(**kwargs)


# ------------------------------------------
#   In-memory MongoEngine test harness
# ------------------------------------------
class _InMemoryQuerySet:
    """Minimal MongoEngine-compatible queryset over an in-memory list of documents."""

    def __init__(self, store: list, filters: dict, q_obj=None, limit=None):
        self._store = store
        self._filters = filters
        self._q_obj = q_obj
        self._limit = limit

    def limit(self, n: int) -> "_InMemoryQuerySet":
        return _InMemoryQuerySet(self._store, self._filters, q_obj=self._q_obj, limit=n)

    def __iter__(self):
        matches = self._matched()
        return iter(matches if self._limit is None else matches[: self._limit])

    @staticmethod
    def _match_field(doc, key: str, expected) -> bool:
        if "__" in key:
            field, op = key.split("__", 1)
        else:
            field, op = key, "eq"

        value = getattr(doc, field, None)
        if op == "eq":
            return value == expected
        if op == "iexact":
            return isinstance(value, str) and isinstance(expected, str) and value.lower() == expected.lower()
        if op == "gt":
            return value is not None and value > expected
        if op == "gte":
            return value is not None and value >= expected
        if op == "lt":
            return value is not None and value < expected
        if op == "lte":
            return value is not None and value <= expected
        raise ValueError(f"Unsupported filter operator: {op}")

    def _match_q(self, doc, q_obj) -> bool:
        from mongoengine.queryset.visitor import Q, QCombination

        if isinstance(q_obj, Q):
            return all(self._match_field(doc, k, v) for k, v in q_obj.query.items())
        if isinstance(q_obj, QCombination):
            if q_obj.operation == QCombination.OR:
                return any(self._match_q(doc, child) for child in q_obj.children)
            return all(self._match_q(doc, child) for child in q_obj.children)
        return True

    def _matched(self) -> list:
        results = []
        for doc in self._store:
            if self._q_obj is not None and not self._match_q(doc, self._q_obj):
                continue
            if all(self._match_field(doc, k, v) for k, v in self._filters.items()):
                results.append(doc)
        return results

    def first(self):
        matches = self._matched()
        return matches[0] if matches else None

    def count(self) -> int:
        return len(self._matched())

    def modify(self, new: bool = False, **updates):
        doc = self.first()
        if doc is None:
            return None
        for key, value in updates.items():
            if key.startswith("set__"):
                setattr(doc, key.removeprefix("set__"), value)
        return doc

    def update(self, **updates) -> int:
        matches = self._matched()
        for doc in matches:
            for key, value in updates.items():
                if key.startswith("set__"):
                    setattr(doc, key.removeprefix("set__"), value)
        return len(matches)


class _InMemoryCollection:
    def __init__(self):
        self.docs: list = []

    def __call__(self, q_obj=None, **filters):
        return _InMemoryQuerySet(self.docs, filters, q_obj=q_obj)

    def save(self, doc):
        if doc not in self.docs:
            self.docs.append(doc)
        return doc


@pytest.fixture
def memory_db(monkeypatch):
    """
    Patch `User`, `MagicLinkToken`, `UserSession`, and `UserHistory` with
    in-memory collections for fast, isolated tests without a MongoDB server.
    """
    collections = {
        "users": _InMemoryCollection(),
        "tokens": _InMemoryCollection(),
        "sessions": _InMemoryCollection(),
        "history": _InMemoryCollection(),
    }

    mapping = [
        (User, collections["users"]),
        (MagicLinkToken, collections["tokens"]),
        (UserSession, collections["sessions"]),
        (UserHistory, collections["history"]),
    ]

    originals = []
    for cls, coll in mapping:
        orig_objects = cls.__dict__.get("objects")
        orig_save = cls.__dict__.get("save")
        orig_delete = cls.__dict__.get("delete")
        originals.append((cls, orig_objects, orig_save, orig_delete))

        def _make_save(collection):
            def _save(self, *args, **kwargs):
                return collection.save(self)
            return _save

        def _make_delete(collection):
            def _delete(self, *args, **kwargs):
                if self in collection.docs:
                    collection.docs.remove(self)
            return _delete

        setattr(cls, "objects", coll)
        setattr(cls, "save", _make_save(coll))
        setattr(cls, "delete", _make_delete(coll))

    try:
        yield SimpleNamespace(**collections)
    finally:
        for cls, orig_objects, orig_save, orig_delete in originals:
            if orig_objects is not None:
                setattr(cls, "objects", orig_objects)
            if orig_save is not None:
                setattr(cls, "save", orig_save)
            elif "save" in cls.__dict__:
                delattr(cls, "save")
            if orig_delete is not None:
                setattr(cls, "delete", orig_delete)
            elif "delete" in cls.__dict__:
                delattr(cls, "delete")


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


def test_auth_settings_from_mapping():
    settings = AuthSettings.from_mapping({
        "magic_link_enabled": "false",
        "magic_link_allow_signup": "no",
        "magic_link_ttl_seconds": "600",
        "magic_link_default_tags": "beta, self-registered",
        "session_ttl_seconds": "3600",
        "session_cookie_secure": "true",
        "session_cookie_samesite": "InvalidValue",
        "public_base_url": "https://patzilla.example.org/",
    })
    assert settings.magic_link_enabled is False
    assert settings.magic_link_allow_signup is False
    assert settings.magic_link_ttl_seconds == 600
    assert settings.magic_link_default_tags == ("beta", "self-registered")
    assert settings.session_ttl_seconds == 3600
    assert settings.session_cookie_secure is True
    assert settings.session_cookie_samesite == "Lax"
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
def test_request_and_consume_magic_link_provisions_new_user(memory_db):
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
    assert len(memory_db.users.docs) == 0
    assert len(memory_db.tokens.docs) == 1
    assert result.delivered is True
    assert len(sent_emails) == 1

    # Extract raw token from emailed URL and confirm DB stores only SHA-256 hash.
    raw_token = parse_qs(urlsplit(result.verify_url).query)["token"][0]
    stored_token = memory_db.tokens.docs[0]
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
    assert len(memory_db.users.docs) == 1
    # The login is recorded by the view, after the session exists, see `record_login`.
    assert [h.action for h in memory_db.history.docs] == ["user-created"]

    # Replay must fail (single-use).
    with pytest.raises(ConsumedTokenError):
        consume_magic_link(raw_token, settings)


def test_consume_magic_link_existing_legacy_user(memory_db):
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
    assert len(memory_db.users.docs) == 1


def test_consume_magic_link_expired_and_invalid_tokens(memory_db):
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


def test_consume_magic_link_blocks_disabled_user(memory_db):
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


def test_consume_magic_link_respects_allow_signup_false(memory_db):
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


def test_request_magic_link_rate_limit(memory_db):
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


def test_request_magic_link_when_disabled(memory_db):
    settings = AuthSettings(magic_link_enabled=False)
    with pytest.raises(MagicLinkDisabledError):
        request_magic_link(
            email="user@example.org",
            settings=settings,
            base_url="http://localhost:6543",
            send_mail_fn=lambda **kwargs: True,
        )


def test_send_magic_link_email_logs_in_dev_when_smtp_unconfigured(caplog):
    settings = _enabled(log_magic_link_in_dev=True)
    verify_url = build_verify_url("dev-token", "http://localhost:6543")
    with caplog.at_level("WARNING"):
        delivered = send_magic_link_email(
            email="dev@example.org",
            verify_url=verify_url,
            ttl_minutes=15,
            request=None,
            settings=settings,
        )
    assert delivered is False
    assert verify_url in caplog.text


# ------------------------------------------
#   Session & cookie tests
# ------------------------------------------
def test_session_lifecycle_renewal_and_revocation(memory_db):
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
    auth_user, auth_session, renewed = authenticate_session(raw_token, settings)
    assert auth_user is not None
    assert renewed is True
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
#   Pyramid request/view/service integration tests
# ------------------------------------------
class _DummyErrors:
    def __init__(self):
        self.status = None
        self.items: list[tuple[str, str, str]] = []

    def add(self, loc: str, name: str, desc: str) -> None:
        self.items.append((loc, name, desc))


def _make_request(**kwargs) -> Any:
    request: Any = DummyRequest(**kwargs)
    request.errors = _DummyErrors()
    # Use a dedicated registry, so settings do not leak into the shared Pyramid registry.
    registry: Any = Registry()
    request.registry = registry
    registry.application_settings = {
        "ip_navigator": {"development_mode": True},
        "auth": {
            "magic_link_enabled": True,
            "magic_link_allow_signup": True,
            "log_magic_link_in_dev": True,
            "public_base_url": "http://localhost:6543",
        },
        "smtp": {"hostname": "{smtp_hostname}"},
    }
    return request


def test_resolve_base_url_never_trusts_host_header():
    request = _make_request(headers={"Host": "attacker.example.org"})
    request.application_url = "https://attacker.example.org"

    with pytest.raises(MagicLinkError) as excinfo:
        resolve_base_url(request, AuthSettings())
    assert excinfo.value.code == "base-url-not-configured"

    settings = AuthSettings(public_base_url="https://patzilla.example.org")
    assert resolve_base_url(request, settings) == "https://patzilla.example.org"


def test_get_client_ip_honors_forwarded_for_only_from_trusted_proxies():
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


def test_is_same_site_request_rejects_cross_site_posts():
    settings = AuthSettings(public_base_url="https://patzilla.example.org")

    assert is_same_site_request(_make_request(headers={}), settings) is True
    assert is_same_site_request(_make_request(headers={"Sec-Fetch-Site": "same-origin"}), settings) is True
    assert is_same_site_request(_make_request(headers={"Sec-Fetch-Site": "cross-site"}), settings) is False
    assert is_same_site_request(
        _make_request(headers={"Origin": "https://evil.example.org"}), settings) is False
    assert is_same_site_request(
        _make_request(headers={"Origin": "https://patzilla.example.org"}), settings) is True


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
    request = _make_request()
    request.registry.application_settings["ip_navigator"] = {"development_mode": "false"}
    assert _is_development_mode(request) is False

    request.registry.application_settings["ip_navigator"] = {"development_mode": "true"}
    assert _is_development_mode(request) is True


def test_response_sets_session_cookie_detects_view_changes():
    settings = _enabled()
    response = Response()
    assert response_sets_session_cookie(response, settings) is False
    set_session_cookie(response, "token-value", settings)
    assert response_sets_session_cookie(response, settings) is True


def test_magic_link_record_is_kept_for_complete_rate_limit_window(memory_db):
    settings = _enabled(magic_link_ttl_seconds=60, magic_link_rate_limit_window_seconds=900)
    request_magic_link(
        email="window@example.org",
        settings=settings,
        base_url="http://localhost:6543",
        send_mail_fn=lambda **kwargs: True,
    )
    token = memory_db.tokens.docs[0]
    assert token.email == "window@example.org"
    assert token.purge_at is not None
    assert (token.purge_at - token.created_at).total_seconds() == pytest.approx(900)


def test_attach_user_cookie_and_nginx_coexistence(memory_db):
    settings = _enabled()
    cookie_user = User(username="cookie@example.org", email="cookie@example.org", email_verified=True)
    cookie_user.save()
    nginx_user = User(username="nginx@example.org", email="nginx@example.org")
    nginx_user.save()

    raw_session, _ = create_session(cookie_user, settings)

    # 1. Native Pyramid session cookie takes precedence.
    req1 = _make_request(cookies={settings.session_cookie_name: raw_session})
    attach_user(SimpleNamespace(request=req1))
    assert req1.user.userid == cookie_user.userid
    assert req1.auth_session is not None

    # 2. Fallback to nginx-auth X-User-Id header when no session cookie is set.
    req2 = _make_request(headers={"X-User-Id": nginx_user.userid})
    attach_user(SimpleNamespace(request=req2))
    assert req2.user.userid == nginx_user.userid
    assert req2.auth_session is None

    # 3. Anonymous placeholder when neither is present.
    req3 = _make_request()
    attach_user(SimpleNamespace(request=req3))
    assert req3.user.is_authenticated is False


def test_identity_api_and_verify_views_end_to_end(memory_db):
    # 1. Request magic link via API (neutral response).
    req_ml = _make_request(
        content_type="application/json",
        json_body={"email": "founder@example.org", "came_from": "/navigator/"},
    )
    resp_ml = identity_magic_link_handler(req_ml)
    assert resp_ml["status"] == "ok"
    assert len(memory_db.tokens.docs) == 1

    # Capture raw token by creating a controlled link for verify view test.
    settings = _enabled()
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
    req_get.method = "GET"
    ctx_get = auth_magic_verify(req_get)
    assert ctx_get["valid"] is True
    assert ctx_get["email"] == "founder2@example.org"

    # 3. POST /auth/magic/verify consumes token, sets HttpOnly cookie, redirects.
    req_post = _make_request(post={"token": raw_token})
    req_post.method = "POST"
    resp_post = auth_magic_verify(req_post)
    assert isinstance(resp_post, HTTPFound)
    assert resp_post.location == "/navigator/?query=battery"
    set_cookie_header = " ".join(resp_post.headers.getall("Set-Cookie"))
    assert "patzilla_session=" in set_cookie_header
    assert "HttpOnly" in set_cookie_header
    # The login is recorded after the session was created, and the nginx-auth cookie is expired.
    assert [h.action for h in memory_db.history.docs][-1] == "magic-link-login"
    assert any(h.startswith("Auth=") and "Max-Age=0" in h for h in resp_post.headers.getall("Set-Cookie"))

    # Extract session cookie value and verify /api/identity/session.
    cookie_val = set_cookie_header.split("patzilla_session=", 1)[1].split(";", 1)[0]
    req_sess = _make_request(cookies={"patzilla_session": cookie_val})
    attach_user(SimpleNamespace(request=req_sess))
    sess_payload = identity_session_handler(req_sess)
    assert sess_payload["authenticated"] is True
    assert sess_payload["user"]["email"] == "founder2@example.org"
    assert "password" not in sess_payload["user"]
    assert "billing" not in sess_payload["user"]

    # 4. Second POST with same token returns error context (single-use).
    req_replay = _make_request(post={"token": raw_token})
    req_replay.method = "POST"
    ctx_replay = auth_magic_verify(req_replay)
    assert ctx_replay["valid"] is False
    assert ctx_replay["error_code"] == "consumed-token"

    # 5. Logout revokes session.
    req_logout = _make_request(cookies={"patzilla_session": cookie_val})
    attach_user(SimpleNamespace(request=req_logout))
    logout_payload = identity_logout_handler(req_logout)
    assert logout_payload["status"] == "ok"
    assert authenticate_session(cookie_val, settings) == (None, None, False)

    # 6. Browser /logout view redirects to /login and clears cookie.
    req_logout_view = _make_request()
    resp_logout_view = logout_view(req_logout_view)
    assert isinstance(resp_logout_view, HTTPFound)
    assert resp_logout_view.location == "/login"

    # 7. Login page exposes magic_link_enabled and sanitizes came_from.
    req_login = _make_request(params={"came_from": "https://evil.example"})
    ctx_login = login_page(req_login)
    assert ctx_login["magic_link_enabled"] is True
    assert ctx_login["came_from"] == ""


def test_password_sign_in_rejects_inactive_account(memory_db):
    user = User(username="suspended@example.org", email="suspended@example.org", status="suspended",
                password=User.crypt500("secret-password"))
    user.save()

    request = _make_request(content_type="application/json",
                            json_body={"username": "suspended@example.org", "password": "secret-password"})
    assert identity_auth_handler(request) is None
    assert request.errors.items[0][1] == "authentication-failed"


def _request_and_extract_token(email: str) -> str:
    res = request_magic_link(
        email=email,
        settings=_enabled(),
        base_url="http://localhost:6543",
        send_mail_fn=lambda **kw: True,
    )
    return parse_qs(urlsplit(res.verify_url).query)["token"][0]


def test_magic_link_signup_creates_session_when_creation_audit_fails(memory_db, monkeypatch, caplog):
    save_history = memory_db.history.save

    def save(doc):
        if doc.action == "user-created":
            raise RuntimeError("Audit write failed")
        return save_history(doc)

    monkeypatch.setattr(memory_db.history, "save", save)
    token = _request_and_extract_token("signup@example.org")
    request = _make_request(post={"token": token})
    request.method = "POST"

    response = auth_magic_verify(request)

    assert isinstance(response, HTTPFound)
    assert response_sets_session_cookie(response, _enabled())
    user, = memory_db.users.docs
    session, = memory_db.sessions.docs
    assert session.userid == user.userid
    assert user.email == "signup@example.org"
    with pytest.raises(ConsumedTokenError):
        inspect_magic_link_token(token)
    assert "Failed to record magic-link signup in user history" in caplog.text


def test_legacy_username_does_not_override_explicit_email(memory_db):
    # The legacy record uses the mailbox as username, but has another verified email.
    legacy = User(username="shared@example.org", email="other@example.org", fullname="Legacy")
    legacy.save()
    owner = User(username="owner@example.org", email="shared@example.org", fullname="Owner")
    owner.save()

    user, _ = consume_magic_link(_request_and_extract_token("shared@example.org"), _enabled())
    assert user.userid == owner.userid


def test_duplicate_explicit_email_is_rejected(memory_db):
    User(username="first@example.org", email="dup@example.org").save()
    User(username="second@example.org", email="dup@example.org").save()

    with pytest.raises(AmbiguousAccountError):
        consume_magic_link(_request_and_extract_token("dup@example.org"), _enabled())


def test_rejected_reservation_is_removed_again(memory_db, monkeypatch):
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
    assert len(memory_db.tokens.docs) == 2


def test_delivery_failure_is_reported_as_magic_link_error(memory_db):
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
        del request.registry.application_settings
        request.registry.settings = {f"auth.{key}": value for key, value in auth.items()}
    else:
        request.registry.application_settings["auth"] = auth
    assert login_page(request)["magic_link_enabled"] is expected


def test_non_object_json_body_yields_empty_payload():
    request = _make_request(content_type="application/json", json_body=[], params={"email": "a@example.org"})
    assert _extract_request_payload(request) == {}


def test_expired_tokens_still_count_toward_rate_limit(memory_db, monkeypatch):
    clock = [datetime.datetime(2026, 1, 1)]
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
