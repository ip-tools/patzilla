# -*- coding: utf-8 -*-
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from munch import Munch

from patzilla.access.generic.exceptions import SearchException
from patzilla.access.generic.search import GenericSearchClient, GenericSearchResponse
from patzilla.util.data.container import SmartMunch


class DummyClient(GenericSearchClient):
    backend_name = "dummy"
    crawl_max_count = 5

    def __init__(self, chunks=None):
        self.backend_name = "dummy"
        self.chunks = chunks or []
        self.calls = []

    def search_method(self, query, options):
        self.calls.append((query, options))
        return self.chunks[len(self.calls) - 1]


class DummyResponse(GenericSearchResponse):
    def read(self):
        self.meta.upstream.name = "dummy"
        self.meta.navigator.postprocess = SmartMunch()
        self.documents = self.input["documents"]
        self.meta.navigator.count_total = len(self.documents)
        self.read_documents()

    def document_to_number(self, document):
        return document["number"]

    def document_to_family_id(self, document):
        return document.get("family")


def make_chunk(numbers, details, total=None):
    return SmartMunch.munchify(
        {
            "meta": {"navigator": {"count_total": total if total is not None else len(numbers)}},
            "numbers": numbers,
            "details": details,
        }
    )


def test_lm_and_search_failed():
    client = DummyClient()
    assert client.lm("message") == "dummy: message"

    error = client.search_failed()
    assert isinstance(error, SearchException)
    assert error.user_info.startswith("Search failed")
    assert str(error) == "unknown"

    legacy = RuntimeError("legacy")
    setattr(legacy, "message", "legacy message")
    response = SimpleNamespace(status_code=500, reason="Server Error", text="upstream response")
    error = client.search_failed(
        user_info="Try again",
        response=response,
        ex=legacy,
        meta={"query": "x"},
    )
    assert error.user_info == "Try again"
    assert str(error) == "RuntimeError: legacy message"


def test_crawl_rejects_unknown_constituents():
    with pytest.raises(ValueError, match="invalid or not implemented"):
        DummyClient().crawl("unknown", "query", 2)


def test_crawl_pub_number(monkeypatch):
    monkeypatch.setattr("patzilla.access.generic.search.time.sleep", lambda seconds: None)
    chunks = [
        make_chunk(["EP1", "EP2"], [{"id": 1}, {"id": 2}], total=5),
        make_chunk(["EP3"], [{"id": 3}]),
        make_chunk(["EP4"], [{"id": 4}]),
    ]
    client = DummyClient(chunks)

    result = client.crawl("pub-number", "query", 2)

    assert client.calls == [
        ("query", SmartMunch({"offset": 0, "limit": 2})),
        ("query", SmartMunch({"offset": 2, "limit": 2})),
        ("query", SmartMunch({"offset": 4, "limit": 2})),
    ]
    assert result["meta"] == {"Success": "true", "MemCount": "4"}
    assert result["numbers"] == ["EP1", "EP2", "EP3", "EP4"]
    assert "details" not in result


def test_crawl_biblio_and_limit(monkeypatch):
    monkeypatch.setattr("patzilla.access.generic.search.time.sleep", lambda seconds: None)
    chunks = [
        make_chunk(["EP1", "EP2"], [{"id": 1}, {"id": 2}], total=5),
        make_chunk(["EP3"], [{"id": 3}]),
        make_chunk(["EP4"], [{"id": 4}]),
    ]
    client = DummyClient(chunks)

    result = client.crawl("biblio", "query", 2)

    assert result["meta"] == {"Success": "true", "MemCount": "4"}
    assert result["details"] == [{"id": 1}, {"id": 2}, {"id": 3}, {"id": 4}]
    assert result["numbers"] == ["EP1", "EP2"]


class FakeResponse(DummyResponse):
    pass


def test_response_read_render_and_numbers():
    response = FakeResponse(
        {"documents": [{"number": "EP666666B1"}, {"number": "EP666667B1", "family": "1"}]}
    )

    assert response.get_length() == 2
    assert response.get_numberlist() == ["EP0666666B1", "EP0666667B1"]
    assert response.get_entries() == response.documents

    rendered = response.render()
    assert rendered.meta is response.meta
    assert rendered.numbers == ["EP0666666B1", "EP0666667B1"]
    assert rendered.details == response.documents


def test_response_read_documents_with_invalid_number():
    response = FakeResponse({"documents": [{}]})
    assert response.documents[0]["publication_number"] is None
    assert response.documents[0]["upstream_provider"] == "dummy"


def test_response_remove_family_members():
    documents = [
        {"number": "EP1", "family": "fam-1"},
        {"number": "EP2", "family": "fam-1"},
        {"number": "EP3", "family": "0"},
        {"number": "EP4", "family": ""},
        {"number": "EP5", "family": "-1"},
        {"number": "EP6", "family": "fam-2"},
    ]
    response = FakeResponse(
        {"documents": documents},
        options={"feature_family_remove": True, "normalize_fix_kindcode": True},
    )

    assert [item["number"] for item in response.documents] == ["EP1", "EP3", "EP4", "EP5", "EP6"]
    assert response.output.navigator.family_members["removed"] == [documents[1]]
    assert response.meta.navigator.postprocess.action == "feature_family_remove"
    assert response.meta.navigator.postprocess.info.removed == 1
