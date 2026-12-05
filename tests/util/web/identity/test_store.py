import datetime
from types import SimpleNamespace
from unittest.mock import MagicMock, Mock

from patzilla.util.web.identity import includeme as identity_includeme
from patzilla.util.web.identity import store
from patzilla.util.web.identity.store import (
    User,
    UserManager,
    UserMetrics,
    UserMetricsManager,
    UserSession,
    ensure_utc_naive,
    setup_mongoengine,
    setup_pymongo,
)


def test_package_includeme_registers_identity_components():
    config = Mock()

    identity_includeme(config)

    config.include.assert_any_call(".store")
    config.include.assert_any_call(".service")


def test_store_includeme_registers_bootstrapping():
    config = Mock()

    store.includeme(config)

    config.add_subscriber.assert_any_call(store.setup_mongoengine, "pyramid.events.ApplicationCreated")
    config.add_subscriber.assert_any_call(store.provision_users, "pyramid.events.ApplicationCreated")
    config.registry.registerUtility.assert_called_once()


def test_provision_users_is_disabled():
    assert store.provision_users(SimpleNamespace()) is None


def test_ensure_utc_naive_normalizes_aware_datetimes():
    aware = datetime.datetime(
        2026, 12, 5, 12, 0, tzinfo=datetime.timezone(datetime.timedelta(hours=2))
    )
    naive = datetime.datetime(2026, 12, 5, 12, 0)

    assert ensure_utc_naive(aware) == datetime.datetime(2026, 12, 5, 10, 0)
    assert ensure_utc_naive(naive) is naive


def test_setup_mongoengine_skips_without_uri(caplog):
    event = SimpleNamespace(app=SimpleNamespace(registry=SimpleNamespace(settings={})))

    setup_mongoengine(event)

    assert "No user identity database enabled" in caplog.text


def test_setup_mongoengine_connects_to_configured_database(monkeypatch):
    connect = Mock()
    monkeypatch.setattr(store, "mongoengine_connect", connect)
    uri = "mongodb://localhost:27017/patzilla_test"
    event = SimpleNamespace(app=SimpleNamespace(registry=SimpleNamespace(
        settings={"mongodb.patzilla.uri": uri}
    )))

    setup_mongoengine(event)

    connect.assert_called_once_with("patzilla_test", host=uri)


def test_setup_mongoengine_logs_connection_failure(monkeypatch, caplog):
    monkeypatch.setattr(
        store, "mongoengine_connect", Mock(side_effect=RuntimeError("connection refused"))
    )
    uri = "mongodb://localhost:27017/patzilla_test"
    event = SimpleNamespace(app=SimpleNamespace(registry=SimpleNamespace(
        settings={"mongodb.patzilla.uri": uri}
    )))

    setup_mongoengine(event)

    assert "Failed to connect to MongoDB database" in caplog.text


def test_setup_pymongo_attaches_database(monkeypatch):
    database = object()
    client = MagicMock()
    client.__getitem__.return_value = database
    mongo_client = Mock(return_value=client)
    monkeypatch.setattr(store, "MongoClient", mongo_client)
    uri = "mongodb://localhost:27017/patzilla_test"
    request = SimpleNamespace(registry=SimpleNamespace(settings={"mongodb.patzilla.uri": uri}))

    setup_pymongo(SimpleNamespace(request=request))

    mongo_client.assert_called_once_with(uri)
    client.__getitem__.assert_called_once_with("patzilla_test")
    assert request.db is database


def test_user_password_hashing_and_check_password(mongo_db):
    user = User(username="hash-password@example.org", password="plain-secret")
    user.save()

    assert user.password.startswith("$p5k2$")
    assert user.check_password("plain-secret") is True
    assert user.check_password("wrong-password") is False

    user_without_password = User(username="no-password@example.org")
    user_without_password.save()
    assert user_without_password.check_password("anything") is False


def test_user_session_validity():
    now = datetime.datetime(2026, 1, 1, 12, 0)
    session = UserSession(
        session_hash="session-hash",
        userid="user-1",
        expires_at=now + datetime.timedelta(hours=1),
    )

    assert session.is_valid(now) is True

    session.revoked_at = now
    assert session.is_valid(now) is False
    session.revoked_at = None

    session.expires_at = None
    assert session.is_valid(now) is False

    session.expires_at = now - datetime.timedelta(seconds=1)
    assert session.is_valid(now) is False

    # An aware reference time is normalized to naive UTC.
    aware_now = now.replace(tzinfo=datetime.timezone.utc)
    session.expires_at = now + datetime.timedelta(hours=1)
    assert session.is_valid(aware_now) is True

    session.expires_at = store.utcnow() + datetime.timedelta(hours=1)
    assert session.is_valid() is True


def test_measure_upstream_creates_and_updates_metrics(mongo_db, monkeypatch):
    request = SimpleNamespace(user=SimpleNamespace(userid="user-1"))
    monkeypatch.setattr(store, "get_current_request", lambda: request)
    manager = UserMetricsManager()

    manager.measure_upstream("ops", 100)
    metrics = UserMetrics.objects.get(userid="user-1")  # ty: ignore[unresolved-attribute]
    assert metrics.transfer["ops"] == {"total_response_size": 100, "message_count": 1}

    manager.measure_upstream("ops", 50)
    metrics.reload()
    assert metrics.transfer["ops"] == {"total_response_size": 150, "message_count": 2}


def test_measure_upstream_skips_request_without_user(mongo_db, monkeypatch):
    monkeypatch.setattr(store, "get_current_request", lambda: SimpleNamespace())

    UserMetricsManager().measure_upstream("ops", 100)

    assert UserMetrics.objects.count() == 0  # ty: ignore[unresolved-attribute]


def test_user_manager_requires_fields(caplog):
    assert UserManager.add_user(username="missing-password@example.org") is None
    assert 'Option "--password" required.' in caplog.text


def test_user_manager_creates_user_and_rejects_duplicate(mongo_db, caplog):
    user = UserManager.add_user(
        username="managed@example.org",
        password="secret-password",
        fullname="Managed User",
        tags=["trial"],
    )

    assert user is not None
    assert user.check_password("secret-password") is True
    assert User.objects(username="managed@example.org").count() == 1  # ty: ignore[unresolved-attribute]

    assert UserManager.add_user(
        username="managed@example.org",
        password="another-password",
        fullname="Duplicate User",
    ) is None
    assert 'User with username "managed@example.org" already exists.' in caplog.text
