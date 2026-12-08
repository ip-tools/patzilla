# -*- coding: utf-8 -*-
from types import SimpleNamespace

import pytest
from fastapi import HTTPException
from starlette.responses import Response

from patzilla.navigator.services import uspto as service
from patzilla.util.data.container import SmartMunch


class FakeClient:
    """Minimal client stand-in for service tests."""
    def __init__(self, data=None, document=None):
        """Initialize the test double."""
        self.data = data
        self.document = document
        self.calls = []

    def search_real(self, query, options=None):
        """Record a search call and return canned data."""
        self.calls.append((query, options))
        return self.data

    def get_document(self, document_number):
        """Record a document lookup and return canned data."""
        self.calls.append(document_number)
        return self.document


def make_result(count=1):
    """Build a generic search result for service tests."""
    return SmartMunch.munchify({
        "meta": {"navigator": {"count_total": count}},
        "numbers": ["US11646472"],
        "details": [{"publication_number": "US11646472"}],
    })


def test_search_handler_returns_results():
    """Test search handler returns results."""
    client = FakeClient(data=make_result())
    response = Response()

    result = service.uspto_published_data_search_handler(
        response, client, {"expression": "applicationMetaData.patentNumber:11646472"}
    )

    assert result["numbers"] == ["US11646472"]
    assert response.headers["x-patzilla-query-keywords"] == '["11646472"]'


def test_search_handler_returns_404_for_empty_results():
    """Test search handler returns 404 for empty results."""
    class EmptyClient(FakeClient):
        """Client that reports an empty result set."""
        def search_real(self, query, options=None):
            """Record a search call and return canned data."""
            return make_result(count=0)

    client = EmptyClient()
    response = Response()

    result = service.uspto_published_data_search_handler(response, client, {"expression": "test"})
    assert response.status_code == 404
    assert result["numbers"] == ["US11646472"]


def test_document_handler_returns_document():
    """Test document handler returns document."""
    client = FakeClient(document={"patent_number": "11646472"})
    assert service.uspto_document_handler("US11646472", client) == {"patent_number": "11646472"}


def test_document_handler_returns_404():
    """Test document handler returns 404."""
    client = FakeClient(document=None)
    with pytest.raises(HTTPException) as ex:
        service.uspto_document_handler("US11646472", client)
    assert ex.value.status_code == 404


def test_document_handler_rejects_invalid_number():
    """Test document handler rejects invalid number."""
    class InvalidClient(FakeClient):
        """Client that rejects invalid document numbers."""
        def get_document(self, document_number):
            """Record a document lookup and return canned data."""
            raise ValueError("invalid")

    with pytest.raises(HTTPException) as ex:
        service.uspto_document_handler("XXX", InvalidClient())
    assert ex.value.status_code == 400


def test_crawl_handler_delegates(monkeypatch):
    """Test crawl handler delegates."""
    captured = {}

    def crawl(client, constituents, query, chunksize):
        """Capture crawler arguments and return canned numbers."""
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
