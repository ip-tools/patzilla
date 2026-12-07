# -*- coding: utf-8 -*-
from types import SimpleNamespace

import pytest
from fastapi import HTTPException
from starlette.responses import Response

from patzilla.navigator.services import uspto as service
from patzilla.util.data.container import SmartMunch


class FakeClient:
    def __init__(self, data=None, document=None):
        self.data = data
        self.document = document
        self.calls = []

    def search_real(self, query, options=None):
        self.calls.append((query, options))
        return self.data

    def get_document(self, document_number):
        self.calls.append(document_number)
        return self.document


def make_result(count=1):
    return SmartMunch.munchify({
        "meta": {"navigator": {"count_total": count}},
        "numbers": ["US11646472"],
        "details": [{"publication_number": "US11646472"}],
    })


def test_search_handler_returns_results():
    client = FakeClient(data=make_result())
    response = Response()

    result = service.uspto_published_data_search_handler(
        response, client, {"expression": "applicationMetaData.patentNumber:11646472"}
    )

    assert result["numbers"] == ["US11646472"]
    assert response.headers["x-patzilla-query-keywords"] == '["11646472"]'


def test_search_handler_returns_404_for_empty_results():
    class EmptyClient(FakeClient):
        def search_real(self, query, options=None):
            return make_result(count=0)

    client = EmptyClient()
    response = Response()

    result = service.uspto_published_data_search_handler(response, client, {"expression": "test"})
    assert response.status_code == 404
    assert result["numbers"] == ["US11646472"]


def test_document_handler_returns_document():
    client = FakeClient(document={"patent_number": "11646472"})
    assert service.uspto_document_handler("US11646472", client) == {"patent_number": "11646472"}


def test_document_handler_returns_404():
    client = FakeClient(document=None)
    with pytest.raises(HTTPException) as ex:
        service.uspto_document_handler("US11646472", client)
    assert ex.value.status_code == 404


def test_document_handler_rejects_invalid_number():
    class InvalidClient(FakeClient):
        def get_document(self, document_number):
            raise ValueError("invalid")

    with pytest.raises(HTTPException) as ex:
        service.uspto_document_handler("XXX", InvalidClient())
    assert ex.value.status_code == 400


def test_crawl_handler_delegates(monkeypatch):
    captured = {}

    def crawl(client, constituents, query, chunksize):
        captured.update({
            "constituents": constituents,
            "expression": query.expression,
            "chunksize": chunksize,
        })
        return {"numbers": ["US11646472"]}

    monkeypatch.setattr(service, "uspto_opendata_crawl", crawl)
    result = service.uspto_published_data_crawl_handler(
        FakeClient(), {"expression": "test", "chunksize": "10"}, constituents="pub-number"
    )
    assert result == {"numbers": ["US11646472"]}
    assert captured == {"constituents": "pub-number", "expression": "test", "chunksize": 10}
