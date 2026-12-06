# -*- coding: utf-8 -*-
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from fastapi import HTTPException, Response

from patzilla.access.dpma import dpmaregister
from patzilla.access.generic.exceptions import NoResultsException, ServiceError
from patzilla.navigator.services import dpma
from patzilla.util.data.container import SmartMunch


def test_status_handlers(monkeypatch):
    monkeypatch.setattr(dpma, "dpma_published_data_search_real", lambda query, options: {"ok": True})
    assert dpma.status_upstream_depatisnet_handler() == "OK"

    monkeypatch.setattr(dpma, "depatisconnect_claims_handler_real", lambda patent: {"xml": "claims"})
    assert dpma.status_upstream_depatisconnect_handler() == "OK"

    monkeypatch.setattr(dpma.dpmaregister, "access_register", lambda *args: '{"ok": true}')
    assert dpma.status_upstream_dpmaregister_handler() == "OK"


def test_prepare_search_cql(monkeypatch):
    search = SimpleNamespace(expression="pn=EP1", keywords_origin="dpma", keywords=["EP1"])
    monkeypatch.setattr(dpma, "cql_prepare_query", lambda expression: search)
    monkeypatch.setattr(dpma, "request_to_options", lambda params, options: options.update({"limit": 10}))
    monkeypatch.setattr(dpma, "keywords_to_response", Mock())

    result, options = dpma.prepare_search({"expression": "pn=EP1"}, Response())
    assert result is search
    assert options == {"syntax": "cql", "limit": 10}


def test_prepare_search_ikofax(monkeypatch):
    search = SimpleNamespace(expression="pn=EP1", keywords_origin="dpma", keywords=[])
    monkeypatch.setattr(dpma, "ikofax_prepare_query", lambda expression: search)
    monkeypatch.setattr(dpma, "cql_prepare_query", Mock(side_effect=AssertionError("should not be called")))
    monkeypatch.setattr(dpma, "request_to_options", lambda params, options: None)
    monkeypatch.setattr(dpma, "keywords_to_response", Mock())

    result, options = dpma.prepare_search(
        {
            "expression": "ikofax:pn=EP1",
            "query_data[modifiers][syntax-ikofax]": "true",
        },
        Response(),
    )
    assert result is search
    assert options["syntax"] == "ikofax"


def test_depatisnet_search_handler_success(monkeypatch):
    search = SimpleNamespace(expression="expr")
    monkeypatch.setattr(dpma, "prepare_search", lambda params, response: (search, {}))
    monkeypatch.setattr(dpma, "dpma_published_data_search", Mock(return_value="data"))
    response = Response()

    assert dpma.depatisnet_published_data_search_handler({}, response) == "data"


def test_depatisnet_search_handler_errors(monkeypatch):
    search = SimpleNamespace(expression="expr")
    response = Response()

    monkeypatch.setattr(dpma, "prepare_search", lambda params, response: (search, {}))

    monkeypatch.setattr(dpma, "dpma_published_data_search", Mock(side_effect=SyntaxError("bad")))
    with pytest.raises(ServiceError) as exc_info:
        dpma.depatisnet_published_data_search_handler({}, response)
    assert exc_info.value.errors[0]["name"] == "expression"

    error = NoResultsException("none", data={"details": []})
    monkeypatch.setattr(dpma, "dpma_published_data_search", Mock(side_effect=error))
    assert dpma.depatisnet_published_data_search_handler({}, response) == {"details": []}
    assert response.status_code == 404

    monkeypatch.setattr(dpma, "dpma_published_data_search", Mock(side_effect=RuntimeError("failed")))
    monkeypatch.setattr(dpma, "handle_generic_exception", lambda *args: "generic")
    with pytest.raises(ServiceError) as exc_info:
        dpma.depatisnet_published_data_search_handler({}, response)
    assert exc_info.value.errors[0]["name"] == "search"


def test_depatisnet_crawl_handler(monkeypatch):
    search = SimpleNamespace(expression="expr")
    monkeypatch.setattr(dpma, "prepare_search", lambda params, response: (search, {}))
    monkeypatch.setattr(dpma, "dpma_published_data_search", Mock(return_value="data"))
    assert dpma.depatisnet_published_data_crawl_handler({}, Response()) == "data"

    monkeypatch.setattr(dpma, "dpma_published_data_search", Mock(side_effect=SyntaxError("bad")))
    with pytest.raises(ServiceError) as exc_info:
        dpma.depatisnet_published_data_crawl_handler({}, Response())
    assert exc_info.value.errors[0]["name"] == "expression"

    error = RuntimeError("failed")
    setattr(error, "http_response", "response")
    monkeypatch.setattr(dpma, "dpma_published_data_search", Mock(side_effect=error))
    with pytest.raises(ServiceError) as exc_info:
        dpma.depatisnet_published_data_crawl_handler({}, Response())
    assert exc_info.value.errors[0]["name"] == "crawl"


def test_dpma_published_data_search_real(monkeypatch):
    class FakeAccess:
        def search_patents(self, query, options):
            return SmartMunch.munchify({"meta": {"navigator": {"count_total": 1}}, "numbers": ["EP1"]})

    monkeypatch.setattr(dpma, "DpmaDepatisnetAccess", FakeAccess)
    result = dpma.dpma_published_data_search_real("query", None)
    assert result.numbers == ["EP1"]

    class EmptyAccess:
        def search_patents(self, query, options):
            return SmartMunch.munchify({"meta": {"navigator": {"count_total": 0}}})

    monkeypatch.setattr(dpma, "DpmaDepatisnetAccess", EmptyAccess)
    with pytest.raises(NoResultsException):
        dpma.dpma_published_data_search_real("query", {})


def test_claims_handler(monkeypatch):
    monkeypatch.setattr(dpma, "espacenet_claims_handler", lambda patent: {"xml": "claims"})
    assert dpma.depatisconnect_claims_handler("EP1") == {"xml": "claims"}

    def broken(patent):
        raise RuntimeError("failed")

    monkeypatch.setattr(dpma, "espacenet_claims_handler", broken)
    with pytest.raises(RuntimeError):
        dpma.depatisconnect_claims_handler("EP1")


def test_claims_handler_real(monkeypatch):
    monkeypatch.setattr(dpma, "depatisconnect_claims", lambda patent: {"xml": "claims"})
    assert dpma.depatisconnect_claims_handler_real("EP1") == {"xml": "claims"}

    monkeypatch.setattr(dpma, "depatisconnect_claims", Mock(side_effect=KeyError("missing")))
    with pytest.raises(HTTPException) as exc_info:
        dpma.depatisconnect_claims_handler_real("EP1")
    assert exc_info.value.status_code == 404

    monkeypatch.setattr(dpma, "depatisconnect_claims", Mock(side_effect=ValueError("invalid")))
    with pytest.raises(HTTPException) as exc_info:
        dpma.depatisconnect_claims_handler_real("EP1")
    assert exc_info.value.status_code == 400

    monkeypatch.setattr(dpma, "depatisconnect_claims", Mock(side_effect=RuntimeError("unknown")))
    with pytest.raises(HTTPException) as exc_info:
        dpma.depatisconnect_claims_handler_real("EP1")
    assert exc_info.value.status_code == 400


def test_description_handler(monkeypatch):
    monkeypatch.setattr(dpma, "espacenet_description_handler", lambda patent: {"xml": "description"})
    assert dpma.depatisconnect_description_handler("EP1") == {"xml": "description"}

    monkeypatch.setattr(dpma, "espacenet_description_handler", Mock(side_effect=RuntimeError("failed")))
    with pytest.raises(RuntimeError):
        dpma.depatisconnect_description_handler("EP1")


def test_description_handler_real(monkeypatch):
    monkeypatch.setattr(dpma, "depatisconnect_description", lambda patent: {"xml": "description"})
    assert dpma.depatisconnect_description_handler_real("EP1") == {"xml": "description"}

    monkeypatch.setattr(dpma, "depatisconnect_description", lambda patent: {"xml": ""})
    with pytest.raises(HTTPException) as exc_info:
        dpma.depatisconnect_description_handler_real("EP1")
    assert exc_info.value.status_code == 404

    monkeypatch.setattr(dpma, "depatisconnect_description", Mock(side_effect=ValueError("invalid")))
    with pytest.raises(HTTPException) as exc_info:
        dpma.depatisconnect_description_handler_real("EP1")
    assert exc_info.value.status_code == 400

    monkeypatch.setattr(dpma, "depatisconnect_description", Mock(side_effect=RuntimeError("unknown")))
    with pytest.raises(HTTPException) as exc_info:
        dpma.depatisconnect_description_handler_real("EP1")
    assert exc_info.value.status_code == 400


def test_abstract_handler(monkeypatch):
    monkeypatch.setattr(dpma, "depatisconnect_abstracts", lambda patent, language: {"xml": "abstract"})
    assert dpma.depatisconnect_abstract_handler("EP1", "en") == {"xml": "abstract"}

    monkeypatch.setattr(dpma, "depatisconnect_abstracts", Mock(side_effect=KeyError("missing")))
    with pytest.raises(HTTPException) as exc_info:
        dpma.depatisconnect_abstract_handler("EP1")
    assert exc_info.value.status_code == 404

    monkeypatch.setattr(dpma, "depatisconnect_abstracts", Mock(side_effect=ValueError("invalid")))
    with pytest.raises(HTTPException) as exc_info:
        dpma.depatisconnect_abstract_handler("EP1")
    assert exc_info.value.status_code == 400


def test_dpma_register_handler(monkeypatch):
    monkeypatch.setattr(dpma.dpmaregister, "access_register", lambda *args: "payload")

    for format, media_type in [
        ("xml", "application/xml"),
        ("json", "application/json"),
        ("html-compact", "text/html"),
        ("pdf", "application/pdf"),
        ("url", "text/uri-list"),
        ("unknown", None),
    ]:
        response = dpma.dpma_register_handler("patent", "EP1", format)
        assert response.body == b"payload"
        assert response.media_type == media_type

    with pytest.raises(HTTPException) as exc_info:
        dpma.dpma_register_handler("trademark", "EP1", "xml")
    assert exc_info.value.status_code == 400

    monkeypatch.setattr(
        dpma.dpmaregister, "access_register", Mock(side_effect=dpmaregister.NoResults("missing"))
    )
    with pytest.raises(HTTPException) as exc_info:
        dpma.dpma_register_handler("patent", "EP1", "xml")
    assert exc_info.value.status_code == 404

    monkeypatch.setattr(
        dpma.dpmaregister, "access_register", Mock(side_effect=dpmaregister.UnknownFormat("bad"))
    )
    with pytest.raises(HTTPException) as exc_info:
        dpma.dpma_register_handler("patent", "EP1", "xml")
    assert exc_info.value.status_code == 400

    monkeypatch.setattr(dpma.dpmaregister, "access_register", Mock(side_effect=ValueError("bad")))
    with pytest.raises(HTTPException) as exc_info:
        dpma.dpma_register_handler("patent", "EP1", "xml")
    assert exc_info.value.status_code == 400
