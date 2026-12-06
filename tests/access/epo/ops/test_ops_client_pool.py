# -*- coding: utf-8 -*-
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from starlette.exceptions import HTTPException

from patzilla.access.epo.ops import client


def datasource_settings():
    return SimpleNamespace(
        datasource=SimpleNamespace(
            ops=SimpleNamespace(
                api_consumer_key="consumer-key",
                api_consumer_secret="consumer-secret",
            )
        )
    )


def test_create_pool():
    metrics = Mock()
    pool = client.create_pool(None, metrics_manager=metrics)
    assert isinstance(pool, client.OpsClientPool)
    assert pool.metrics_manager is metrics


def test_credentials_from_settings():
    assert client.OpsCredentialsGetter.from_settings(datasource_settings()) == {
        "consumer_key": "consumer-key",
        "consumer_secret": "consumer-secret",
    }


def test_credentials_from_environment(monkeypatch):
    monkeypatch.setenv("OPS_API_CONSUMER_KEY", "key")
    monkeypatch.setenv("OPS_API_CONSUMER_SECRET", "secret")
    assert client.OpsCredentialsGetter.from_environment() == {
        "consumer_key": "key",
        "consumer_secret": "secret",
    }

    monkeypatch.setenv("OPS_API_CONSUMER_SECRET", "")
    with pytest.raises(KeyError):
        client.OpsCredentialsGetter.from_environment()


def test_pool_requires_credentials():
    pool = client.OpsClientPool()
    with pytest.raises(HTTPException) as exc_info:
        pool.get("user-1")
    assert exc_info.value.status_code == 401


def test_pool_creates_and_reuses_client(monkeypatch):
    created = []

    def factory(key, secret, metrics_manager=None):
        created.append((key, secret, metrics_manager))
        return SimpleNamespace(key=key, secret=secret, metrics_manager=metrics_manager)

    monkeypatch.setattr(client, "ops_client_factory", factory)
    metrics = Mock()
    pool = client.OpsClientPool(metrics_manager=metrics)

    ops = pool.get("user-1", credentials={"consumer_key": "key", "consumer_secret": "secret"})
    assert ops.key == "key"
    assert ops.secret == "secret"
    assert ops.metrics_manager is metrics
    assert len(created) == 1

    assert pool.get("user-1") is ops
    assert len(created) == 1


def test_ops_client_factory(monkeypatch):
    epo_client = Mock(return_value=SimpleNamespace())
    monkeypatch.setattr(client.epo_ops, "Client", epo_client)
    metrics = Mock()

    ops = client.ops_client_factory("key", "secret", metrics_manager=metrics)

    epo_client.assert_called_once_with(
        key="key",
        secret="secret",
        accept_type="json",
        middlewares=[],
    )
    assert ops.metrics_manager is metrics

    ops = client.ops_client_factory("key", "secret")
    assert ops.metrics_manager is not None


def test_user_bound_client_delegates():
    shared = SimpleNamespace(value=1)
    bound = client.UserBoundClient(shared, userid="user-1")

    assert bound.userid == "user-1"
    assert bound.value == 1

    bound.value = 2
    assert shared.value == 2

    bound.extra = "attribute"
    assert shared.extra == "attribute"
