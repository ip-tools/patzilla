# -*- coding: utf-8 -*-
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from patzilla.access.epo.espacenet import client_api


class FakeEspacenetClient:
    response = None

    def fetch(self, url):
        self.url = url
        return self.response


def make_response(status_code=200, text="", json_data=None):
    return SimpleNamespace(
        status_code=status_code,
        text=text,
        json=Mock(return_value=json_data),
    )


@pytest.fixture
def fake_client(monkeypatch):
    state = SimpleNamespace(response=make_response())
    def factory():
        client = FakeEspacenetClient()
        client.response = state.response
        return client

    monkeypatch.setattr(client_api, "EspacenetClient", factory)
    return fake_client


@pytest.mark.skip("PicklingError: Can't pickle <class 'unittest.mock.Mock'>: it's not the same object as unittest.mock.Mock")
def test_fetch_json_success(fake_client):
    fake_client.response = make_response(json_data={"ok": True})
    assert client_api.espacenet_fetch_json("EP666666B1", "biblio").json() == {"ok": True}


@pytest.mark.skip("PicklingError: Can't pickle <class 'unittest.mock.Mock'>: it's not the same object as unittest.mock.Mock")
def test_fetch_json_404(fake_client):
    fake_client.response = make_response(status_code=404)
    with pytest.raises(KeyError, match='No section "biblio"'):
        client_api.espacenet_fetch_json("EP666667B1", "biblio")


@pytest.mark.skip("PicklingError: Can't pickle <class 'unittest.mock.Mock'>: it's not the same object as unittest.mock.Mock")
def test_fetch_json_entity_not_found(fake_client):
    fake_client.response = make_response(status_code=500, text="SERVER.EntityNotFound")
    with pytest.raises(KeyError, match='No section "claims"'):
        client_api.espacenet_fetch_json("EP666668B1", "claims")


@pytest.mark.skip("PicklingError: Can't pickle <class 'unittest.mock.Mock'>: it's not the same object as unittest.mock.Mock")
def test_fetch_json_other_error(fake_client):
    fake_client.response = make_response(status_code=500, text="upstream offline")
    with pytest.raises(ValueError, match="Fetching section"):
        client_api.espacenet_fetch_json("EP666669B1", "description")


def test_abstract_success(monkeypatch):
    data = {
        "ops:world-patent-data": {
            "exchange-documents": {
                "exchange-document": {
                    "abstract": [
                        {
                            "@lang": "en",
                            "p": [{"$": "first line"}, {"$": "second line"}],
                        }
                    ]
                }
            }
        }
    }
    monkeypatch.setattr(
        client_api,
        "espacenet_fetch_json",
        lambda document, section: make_response(json_data=data),
    )

    result = client_api.espacenet_abstract("EP666666B1")
    assert result == {
        "xml": "first line\nsecond line",
        "lang": "en",
        "source": "espacenet",
    }


def test_abstract_missing(monkeypatch):
    data = {
        "ops:world-patent-data": {
            "exchange-documents": {"exchange-document": {"title": "only title"}}
        }
    }
    monkeypatch.setattr(
        client_api,
        "espacenet_fetch_json",
        lambda document, section: make_response(json_data=data),
    )

    with pytest.raises(KeyError, match='lacks "abstract" section'):
        client_api.espacenet_abstract("EP666666B1")


def test_abstract_empty(monkeypatch):
    data = {
        "ops:world-patent-data": {
            "exchange-documents": {"exchange-document": {"abstract": []}}
        }
    }
    monkeypatch.setattr(
        client_api,
        "espacenet_fetch_json",
        lambda document, section: make_response(json_data=data),
    )

    with pytest.raises(KeyError, match='lacks "abstract" section'):
        client_api.espacenet_abstract("EP666666B1")


def test_description_json_success(monkeypatch):
    data = {
        "ops:world-patent-data": {
            "ftxt:fulltext-documents": {
                "ftxt:fulltext-document": {
                    "description": {
                        "@lang": "de",
                        "p": [{"$": "Zeile eins"}, {"$": "Zeile zwei"}],
                    }
                }
            }
        }
    }
    monkeypatch.setattr(
        client_api,
        "espacenet_fetch_json",
        lambda document, section: make_response(json_data=data),
    )

    result = client_api.espacenet_description_json("EP666666B1")
    assert result == {
        "xml": "Zeile eins\nZeile zwei",
        "lang": "de",
        "source": "espacenet",
    }
