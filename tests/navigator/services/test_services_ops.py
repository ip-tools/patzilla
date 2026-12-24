# -*- coding: utf-8 -*-
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from epo_ops.exceptions import InvalidConstituent
from fastapi import Response
from starlette.requests import Request

from patzilla.access.generic.exceptions import NoResultsException, ServiceError
from patzilla.navigator.services import ops


def make_request(accept="application/json"):
    return Request({"type": "http", "headers": [(b"accept", accept.encode())]})


def test_status_handler(monkeypatch):
    monkeypatch.setattr(ops, "ops_published_data_search_real", lambda *args: {"ok": True})
    assert ops.status_upstream_ops_handler("client") == "OK"

    monkeypatch.setattr(ops, "ops_published_data_search_real", lambda *args: None)
    with pytest.raises(AssertionError):
        ops.status_upstream_ops_handler("client")


def test_search_handler_success(monkeypatch):
    search = SimpleNamespace(
        expression="pn=EP1", keywords_origin="ops", keywords=["EP1"]
    )
    monkeypatch.setattr(ops, "cql_prepare_query", lambda expression: search)
    monkeypatch.setattr(ops, "ops_published_data_search", Mock(return_value="data"))
    monkeypatch.setattr(ops, "keywords_to_response", Mock())
    response = Response()

    assert ops.ops_published_data_search_handler(
        response, "client", expression="pn:EP1", constituents="biblio", range="1-25"
    ) == "data"


def test_search_handler_family_swap(monkeypatch):
    search = SimpleNamespace(
        expression="pn=EP1", keywords_origin="ops", keywords=["EP1"]
    )
    result = SimpleNamespace(data="swapped")
    monkeypatch.setattr(ops, "cql_prepare_query", lambda expression: search)
    monkeypatch.setattr(ops, "ops_published_data_search_swap_family", Mock(return_value=result))
    monkeypatch.setattr(ops, "keywords_to_response", Mock())

    assert ops.ops_published_data_search_handler(
        Response(), "client", expression="pn:EP1", family_swap_default=True
    ) == "swapped"


def test_search_handler_errors(monkeypatch):
    search = SimpleNamespace(
        expression="pn=EP1", keywords_origin="ops", keywords=["EP1"]
    )
    monkeypatch.setattr(ops, "cql_prepare_query", lambda expression: search)
    monkeypatch.setattr(ops, "keywords_to_response", Mock())

    error = NoResultsException("none", data={"numbers": []})
    monkeypatch.setattr(ops, "ops_published_data_search", Mock(side_effect=error))
    response = Response()
    assert ops.ops_published_data_search_handler(response, "client", expression="pn:EP1") == {"numbers": []}
    assert response.status_code == 404

    monkeypatch.setattr(ops, "ops_published_data_search", Mock(side_effect=RuntimeError("failed")))
    monkeypatch.setattr(ops, "handle_generic_exception", lambda *args: "generic")
    with pytest.raises(ServiceError) as exc_info:
        ops.ops_published_data_search_handler(Response(), "client", expression="pn:EP1")
    assert exc_info.value.errors[0]["name"] == "search"


def test_crawl_handler(monkeypatch):
    search = SimpleNamespace(
        expression="pn=EP1", keywords_origin="ops", keywords=["EP1"]
    )
    monkeypatch.setattr(ops, "cql_prepare_query", lambda expression: search)
    monkeypatch.setattr(ops, "keywords_to_response", Mock())
    monkeypatch.setattr(ops, "ops_published_data_crawl", Mock(return_value="crawl"))

    assert ops.ops_published_data_crawl_handler(
        Response(), "client", constituents="biblio", expression="pn:EP1", chunksize=10
    ) == "crawl"

    monkeypatch.setattr(ops, "ops_published_data_crawl", Mock(side_effect=RuntimeError("failed")))
    with pytest.raises(ServiceError) as exc_info:
        ops.ops_published_data_crawl_handler(Response(), "client", expression="pn:EP1")
    assert exc_info.value.errors[0]["name"] == "query"


def test_simple_handlers(monkeypatch):
    monkeypatch.setattr(ops, "inquire_images", Mock(return_value={"images": []}))
    assert ops.ops_image_info_handler("EP1", "client") == {"images": []}

    monkeypatch.setattr(ops, "get_ops_image", Mock(return_value=b"PDF"))
    response = ops.ops_fullimage_handler("EP1", "client", page=2)
    assert response.body == b"PDF"
    assert response.media_type == "application/pdf"

    monkeypatch.setattr(ops, "ops_claims", Mock(return_value={"claims": True}))
    assert ops.ops_claims_handler("EP1", "client") == {"claims": True}

    monkeypatch.setattr(ops, "ops_description", Mock(return_value={"description": True}))
    assert ops.ops_description_handler("EP1", "client") == {"description": True}

    monkeypatch.setattr(ops, "ops_document_kindcodes", Mock(return_value=["A1"]))
    assert ops.ops_kindcode_handler("EP1", "client") == ["A1"]

    monkeypatch.setattr(ops, "pdf_document_build", Mock(return_value=b"PDF"))
    response = ops.ops_pdf_handler("EP1", "full", "client")
    assert response.body == b"PDF"
    assert response.headers["x-pdf-source"] == "ops"


def test_fullimage_handler_invalid_page():
    """Verify invalid full-image pages return a structured 400 error."""
    with pytest.raises(ServiceError) as exc_info:
        ops.ops_fullimage_handler("EP1", "client", page=0)

    assert exc_info.value.status_code == 400
    assert exc_info.value.errors == [
        {
            "location": "ops-image",
            "name": "page",
            "description": "range must be a positive integer; got 0",
        }
    ]


def test_family_handlers(monkeypatch):
    monkeypatch.setattr(ops, "ops_family_inpadoc", Mock(return_value={"family": True}))
    monkeypatch.setattr(
        ops, "ops_family_publication_docdb_xml", Mock(return_value="<xml/>")
    )

    assert ops.ops_family_inpadoc_handler(
        make_request(), "publication", "EP1", "client", constituents="biblio"
    ) == {"family": True}

    response = ops.ops_family_inpadoc_handler(
        make_request("text/xml"), "publication", "EP1", "client", constituents="biblio"
    )
    assert response.body == b"<xml/>"
    assert response.media_type == "text/xml"


@pytest.mark.parametrize("accept", ["application/json", "text/xml"])
def test_family_handler_invalid_input(monkeypatch, accept):
    """Verify family validation failures return a structured 400 error."""
    def fail(*args, **kwargs):
        """Raise an invalid constituent error."""
        raise InvalidConstituent("bad constituent")

    monkeypatch.setattr(ops, "ops_family_inpadoc", fail)
    monkeypatch.setattr(ops, "ops_family_publication_docdb_xml", fail)

    with pytest.raises(ServiceError) as exc_info:
        ops.ops_family_inpadoc_handler(
            make_request(accept), "publication", "EP1", "client", constituents="bogus"
        )

    assert exc_info.value.status_code == 400
    assert exc_info.value.errors == [
        {
            "location": "ops-family",
            "name": "request",
            "description": "bad constituent",
        }
    ]


def test_register_handler(monkeypatch):
    register = Mock(return_value={"register": True})
    monkeypatch.setattr(ops, "ops_register", register)

    assert ops.ops_register_handler(
        make_request(), "publication", "EP1", "client", constituents="biblio"
    ) == {"register": True}

    register.return_value = "<xml/>"
    response = ops.ops_register_handler(
        make_request("text/xml"), "publication", "EP1", "client", constituents="biblio"
    )
    assert response.body == b"<xml/>"
    assert response.media_type == "text/xml"


@pytest.mark.parametrize("accept", ["application/json", "text/xml"])
def test_register_handler_invalid_input(monkeypatch, accept):
    """Verify register validation failures return a structured 400 error."""
    def fail(*args, **kwargs):
        """Raise an invalid constituent error."""
        raise InvalidConstituent("bad constituent")

    monkeypatch.setattr(ops, "ops_register", fail)

    with pytest.raises(ServiceError) as exc_info:
        ops.ops_register_handler(
            make_request(accept), "publication", "EP1", "client", constituents="bogus"
        )

    assert exc_info.value.status_code == 400
    assert exc_info.value.errors == [
        {
            "location": "ops-register",
            "name": "request",
            "description": "bad constituent",
        }
    ]
