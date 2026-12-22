# ty: ignore[missing-attribute]
import datetime
from http.cookies import SimpleCookie
from types import SimpleNamespace

import pytest
from starlette.responses import Response

import patzilla.auth.session as session_module
from patzilla.auth.config import AuthSettings
from patzilla.model.identity import User, UserSession, utcnow


def _make_session():
    settings = AuthSettings(
        session_ttl_seconds=3600,
        session_renewal_threshold_seconds=600,
    )
    user = User(username="***REDACTED_SECRET_ASSIGNMENT***").save()
    token, session = session_module.create_session(user, settings)
    return settings, user, token, session


def test_empty_session_inputs():
    assert session_module.get_active_session("") is None
    assert session_module.revoke_session("") is False
    assert session_module.revoke_all_user_sessions("") == 0


@pytest.mark.parametrize("user_state", ["missing", "inactive"])
def test_authenticate_session_rejects_missing_or_inactive_user(mongo_db, user_state):
    settings, user, token, _ = _make_session()

    if user_state == "missing":
        user.delete()
    else:
        user.status = "disabled"
        user.save()

    assert session_module.authenticate_session(token, settings) == (None, None, False)


def test_session_expires_between_lookup_and_authentication(mongo_db, monkeypatch):
    settings, _, token, stored = _make_session()
    first_now = utcnow() + datetime.timedelta(minutes=5)
    expires_at = first_now + datetime.timedelta(seconds=10)
    UserSession.objects(id=stored.id).update(set__expires_at=expires_at)

    # The lookup sees an active session. The next clock read sees it expired.
    times = iter([first_now, first_now + datetime.timedelta(seconds=20)])
    monkeypatch.setattr(session_module, "utcnow", lambda: next(times))

    assert session_module.authenticate_session(token, settings) == (None, None, False)


def test_authenticate_session_updates_stale_last_seen(mongo_db):
    settings, user, token, stored = _make_session()
    old_last_seen = utcnow() - datetime.timedelta(minutes=10)
    UserSession.objects(id=stored.id).update(set__last_seen_at=old_last_seen)

    auth_user, auth_session, renewed = session_module.authenticate_session(token, settings)

    assert auth_user.userid == user.userid  # ty: ignore[missing-union-attribute]
    assert renewed is False
    assert auth_session.last_seen_at > old_last_seen  # ty: ignore[missing-union-attribute]

    persisted = UserSession.objects(id=stored.id).first()
    assert persisted.last_seen_at > old_last_seen
    # MongoDB stores datetimes with millisecond precision.
    assert abs((auth_session.last_seen_at - persisted.last_seen_at).total_seconds()) < 1  # ty: ignore[missing-union-attribute]


@pytest.mark.parametrize("update_kind", ["renewal", "last_seen"])
@pytest.mark.parametrize("race_result", ["revoked", "updated"])
def test_authenticate_session_reloads_after_update_race(
    mongo_db, monkeypatch, update_kind, race_result
):
    settings, user, token, stored = _make_session()

    if update_kind == "renewal":
        UserSession.objects(id=stored.id).update(
            set__expires_at=utcnow() + datetime.timedelta(seconds=120)
        )
        changed_field = "expires_at"
    else:
        UserSession.objects(id=stored.id).update(
            set__last_seen_at=utcnow() - datetime.timedelta(minutes=10)
        )
        changed_field = "last_seen_at"

    original_lookup = session_module.get_active_session
    calls = []
    original_value = []

    def lookup_with_race(raw_token):
        current = original_lookup(raw_token)
        calls.append(raw_token)

        if len(calls) == 1:
            assert current is not None
            original_value.append(getattr(current, changed_field))

            if race_result == "revoked":
                changes = {"set__revoked_at": utcnow()}
            elif update_kind == "renewal":
                # A competing renewal writes an expiry beyond this request's target.
                changes = {
                    "set__expires_at": utcnow() + datetime.timedelta(hours=2)
                }
            else:
                # A competing write is at or after this request's clock value.
                changes = {
                    "set__last_seen_at": utcnow() + datetime.timedelta(minutes=1)
                }

            assert UserSession.objects(id=stored.id).update(**changes) == 1

        return current

    monkeypatch.setattr(session_module, "get_active_session", lookup_with_race)

    result = session_module.authenticate_session(token, settings)
    assert calls == [token, token]

    if race_result == "revoked":
        assert result == (None, None, False)
        assert UserSession.objects(id=stored.id).first().revoked_at is not None
    else:
        auth_user, auth_session, renewed = result
        persisted = UserSession.objects(id=stored.id).first()

        assert auth_user.userid == user.userid  # ty: ignore[missing-union-attribute]
        assert renewed is False
        assert getattr(auth_session, changed_field) == getattr(persisted, changed_field)
        assert getattr(auth_session, changed_field) > original_value[0]


@pytest.mark.parametrize(
    "configured_secure,req,expected_secure",
    [
        (True, None, True),
        (False, SimpleNamespace(url=SimpleNamespace(scheme="https"), headers={}), True),
        (
            False,
            SimpleNamespace(url=SimpleNamespace(scheme="http"), headers={"X-Forwarded-Proto": "HTTPS"}),
            True,
        ),
        (False, SimpleNamespace(url=SimpleNamespace(scheme="http"), headers={}), False),
        (False, None, False),
    ],
)
def test_session_cookie_secure_attribute(configured_secure, req, expected_secure):
    settings = AuthSettings(session_cookie_secure=configured_secure)
    response = Response()

    session_module.set_session_cookie(response, "test-token", settings, request=req)

    cookie = SimpleCookie()
    cookie.load(response.headers["Set-Cookie"])
    assert cookie[settings.session_cookie_name].value == "test-token"
    assert bool(cookie[settings.session_cookie_name]["secure"]) is expected_secure


@pytest.mark.parametrize(
    "configured_secure,req,expected_secure",
    [
        (True, None, True),
        (False, SimpleNamespace(url=SimpleNamespace(scheme="https"), headers={}), True),
        (
            False,
            SimpleNamespace(url=SimpleNamespace(scheme="http"), headers={"X-Forwarded-Proto": "HTTPS"}),
            True,
        ),
        (False, SimpleNamespace(url=SimpleNamespace(scheme="http"), headers={}), False),
        (False, None, False),
    ],
)
def test_clear_session_cookie_attributes(configured_secure, req, expected_secure):
    settings = AuthSettings(session_cookie_secure=configured_secure, session_cookie_samesite="Strict")
    response = Response()

    session_module.clear_session_cookie(response, settings, request=req)

    header = response.headers["Set-Cookie"]
    cookie = SimpleCookie()
    cookie.load(header)
    morsel = cookie[settings.session_cookie_name]
    assert morsel.value == ""
    assert morsel["max-age"] == "0"
    assert morsel["path"] == "/"
    assert bool(morsel["httponly"]) is True
    assert bool(morsel["secure"]) is expected_secure
    assert morsel["samesite"] == "Strict"
