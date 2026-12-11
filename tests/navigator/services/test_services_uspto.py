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


def test_status_handler_returns_ok():
    """Test the upstream status handler reports a healthy service."""
    client = FakeClient(data=make_result())
    assert service.status_upstream_uspto_handler(client) == "OK"
    assert client.calls[0][0].expression == "applicationNumberText:18045436"
    assert client.calls[0][1].limit == 1


def test_status_handler_rejects_empty_upstream_response():
    """Test the upstream status handler fails on empty responses."""
    with pytest.raises(AssertionError, match="Empty response"):
        service.status_upstream_uspto_handler(FakeClient(data=make_result(count=0)))


@pytest.mark.parametrize(("rank", "offset"), [(1, 0), (21, 0), (91, 0), (101, 100), (121, 100)])
def test_search_handler_fetches_the_bucket_for_the_local_page(rank, offset):
    """The local page must start at the requested upstream rank."""
    client = FakeClient(data=make_result())
    service.uspto_published_data_search_handler(
        Response(), client, {"range_begin": str(rank), "limit": "25"},
    )
    assert client.calls[0][1].offset == offset
    assert client.calls[0][1].limit == 100


def test_search_handler_rejects_invalid_paging():
    """Test invalid paging parameters are reported as service errors."""
    with pytest.raises(service.ServiceError) as ex:
        service.uspto_published_data_search_handler(
            Response(), FakeClient(), {"expression": "test", "range_begin": "invalid"})
    assert ex.value.errors[0]["name"] == "range_begin"


def test_search_handler_wraps_unexpected_errors(monkeypatch):
    """Test unexpected search errors are wrapped for API clients."""
    def fail(client, query, options):
        """Simulate an unexpected search failure."""
        raise RuntimeError("kaputt")

    monkeypatch.setattr(service, "uspto_opendata_search", fail)
    with pytest.raises(service.ServiceError) as ex:
        service.uspto_published_data_search_handler(
            Response(), FakeClient(), {"expression": "test"})
    assert "RuntimeError: kaputt" in ex.value.detail


def test_crawl_handler_rejects_invalid_chunksize():
    """Test invalid chunk sizes are reported as service errors."""
    with pytest.raises(service.ServiceError) as ex:
        service.uspto_published_data_crawl_handler(
            FakeClient(), {"expression": "test", "chunksize": "invalid"})
    assert ex.value.errors[0]["name"] == "chunksize"


def test_crawl_handler_wraps_unexpected_errors(monkeypatch):
    """Test unexpected crawl errors are wrapped for API clients."""
    def fail(client, constituents, query, chunksize):
        """Simulate an unexpected crawler failure."""
        raise RuntimeError("kaputt")

    monkeypatch.setattr(service, "uspto_opendata_crawl", fail)
    with pytest.raises(service.ServiceError) as ex:
        service.uspto_published_data_crawl_handler(
            FakeClient(), {"expression": "test"})
    assert "RuntimeError: kaputt" in ex.value.detail
