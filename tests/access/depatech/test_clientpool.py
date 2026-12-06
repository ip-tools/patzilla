# -*- coding: utf-8 -*-
from types import SimpleNamespace

import pytest
from starlette.exceptions import HTTPException

from patzilla.access.depatech import clientpool


def datasource_settings(depatech=None):
    return SimpleNamespace(datasource=SimpleNamespace(depatech=depatech or {}))


def test_create_pool_from_settings(monkeypatch):
    monkeypatch.delenv("DEPATECH_API_URI", raising=False)
    pool = clientpool.create_pool(datasource_settings({"api_uri": "https://depatech.example/api"}))
    assert isinstance(pool, clientpool.DepaTechClientPool)
    assert pool.api_uri == "https://depatech.example/api"


def test_create_pool_from_environment(monkeypatch):
    monkeypatch.setenv("DEPATECH_API_URI", "https://env.example/api")
    pool = clientpool.create_pool(datasource_settings())
    assert pool.api_uri == "https://env.example/api"


def test_create_pool_without_uri(monkeypatch):
    monkeypatch.delenv("DEPATECH_API_URI", raising=False)
    assert clientpool.create_pool(datasource_settings()) is None


def test_credentials_from_settings():
    credentials = clientpool.DepaTechCredentialsGetter.from_settings(
        datasource_settings(SimpleNamespace(api_username="user", api_password="secret"))
    )
    assert credentials == {"api_username": "user", "api_password": "secret"}


def test_credentials_from_environment(monkeypatch):
    monkeypatch.setenv("DEPATECH_API_USERNAME", "user")
    monkeypatch.setenv("DEPATECH_API_PASSWORD", "secret")
    assert clientpool.DepaTechCredentialsGetter.from_environment() == {
        "api_username": "user",
        "api_password": "secret",
    }

    monkeypatch.setenv("DEPATECH_API_PASSWORD", "")
    with pytest.raises(KeyError):
        clientpool.DepaTechCredentialsGetter.from_environment()


def test_pool_requires_credentials_for_new_client():
    pool = clientpool.DepaTechClientPool("https://depatech.example/api")
    with pytest.raises(HTTPException) as exc_info:
        pool.get("user-1")
    assert exc_info.value.status_code == 401


def test_pool_creates_and_reuses_client(monkeypatch):
    created = []

    class FakeClient:
        def __init__(self, uri, username, password):
            self.uri = uri
            self.username = username
            self.password = password
            created.append(self)

    monkeypatch.setattr(clientpool, "DepaTechClient", FakeClient)
    pool = clientpool.DepaTechClientPool("https://depatech.example/api")

    client = pool.get("user-1", credentials={"api_username": "user", "api_password": "secret"})
    assert client.uri == "https://depatech.example/api"
    assert client.username == "user"
    assert client.password == "secret"
    assert len(created) == 1

    assert pool.get("user-1") is client
    assert len(created) == 1
    assert pool.clients == {"user-1": client}
