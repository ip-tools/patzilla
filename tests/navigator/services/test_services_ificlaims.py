# -*- coding: utf-8 -*-
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from fastapi import HTTPException, Response
from pymongo.errors import OperationFailure

from patzilla.access.generic.exceptions import NoResultsException, SearchException, ServiceError
from patzilla.access.ificlaims.client import (
    IFIClaimsException,
    IFIClaimsFormatException,
    LoginException,
)
from patzilla.navigator.services import ificlaims


def test_status_handler():
    client = Mock()
    client.search_real.return_value = {"ok": True}
    assert ificlaims.status_upstream_ificlaims_handler(client) == "OK"

    client.search_real.return_value = None
    with pytest.raises(AssertionError):
        ificlaims.status_upstream_ificlaims_handler(client)


def test_download_handler_success(monkeypatch):
    response = SimpleNamespace(
        payload=b"payload",
        disposition_inline=True,
        filename="document.xml",
        mimetype="text/xml",
    )
    monkeypatch.setattr(ificlaims, "ificlaims_download", Mock(return_value=response))

    result = ificlaims.ificlaims_download_handler("document", "XML", "client", pretty=True, seq=2)
    assert result.body == b"payload"
    assert result.headers["content-disposition"] == "inline; filename=document.xml"
    assert result.headers["data-source"] == "ifi"


def test_download_handler_attachment(monkeypatch):
    response = SimpleNamespace(
        payload=b"payload",
        disposition_inline=False,
        filename="document.pdf",
        mimetype="application/pdf",
    )
    monkeypatch.setattr(ificlaims, "ificlaims_download", Mock(return_value=response))

    result = ificlaims.ificlaims_download_handler("document", "pdf", "client")
    assert result.headers["content-disposition"] == "attachment; filename=document.pdf"


def test_download_handler_errors(monkeypatch):
    monkeypatch.setattr(
        ificlaims,
        "ificlaims_download",
        Mock(side_effect=IFIClaimsFormatException("unknown format")),
    )
    with pytest.raises(HTTPException) as exc_info:
        ificlaims.ificlaims_download_handler("document", "doc", "client")
    assert exc_info.value.status_code == 404

    monkeypatch.setattr(
        ificlaims,
        "ificlaims_download",
        Mock(side_effect=IFIClaimsException("failed")),
    )
    with pytest.raises(HTTPException) as exc_info:
        ificlaims.ificlaims_download_handler("document", "xml", "client")
    assert exc_info.value.status_code == 400

    monkeypatch.setattr(
        ificlaims,
        "ificlaims_download",
        Mock(return_value=SimpleNamespace(payload=None)),
    )
    with pytest.raises(HTTPException) as exc_info:
        ificlaims.ificlaims_download_handler("document", "xml", "client")
    assert exc_info.value.status_code == 404


def test_deliver_handler_zip(monkeypatch):
    multi = {"report": {}, "results": []}
    monkeypatch.setattr(ificlaims, "ificlaims_download_multi", Mock(return_value=multi))
    monkeypatch.setattr(ificlaims, "zip_multi", lambda data: b"zip")

    result = ificlaims.ificlaims_deliver_handler(
        "zip", "client", formats="xml, pdf", numberlist="EP1,\nEP2,"
    )
    assert result.body == b"zip"
    assert result.media_type == "application/zip"
    assert "filename=ificlaims-delivery_" in result.headers["content-disposition"]

    with pytest.raises(HTTPException) as exc_info:
        ificlaims.ificlaims_deliver_handler("other", "client")
    assert exc_info.value.status_code == 400


def test_search_handler_success(monkeypatch):
    params = {"expression": "pn:EP1", "filter": "", "range_begin": "260"}
    response = Response()
    search = Mock(return_value="data")

    monkeypatch.setattr(
        ificlaims,
        "IFIClaimsParser",
        lambda expression: SimpleNamespace(keywords_origin="ifi", keywords=["EP1"]),
    )
    monkeypatch.setattr(ificlaims, "keywords_to_response", Mock())
    monkeypatch.setattr(ificlaims, "request_to_options", lambda params, options: None)
    monkeypatch.setattr(ificlaims, "ificlaims_search", search)

    assert ificlaims.ificlaims_published_data_search_handler(response, "client", params) == "data"
    assert search.call_args.args[1].expression == "pn:EP1"
    assert search.call_args.args[2].offset == 250


@pytest.mark.parametrize(
    "exception,expected_name,expected_status",
    [
        (LoginException("login failed"), "login", 400),
        (SyntaxError("bad query"), "expression", 400),
        (SearchException("search failed"), "search", 400),
        (OperationFailure("database failed"), "internals", 400),
        (RuntimeError("unexpected"), "search", 400),
    ],
)
def test_search_handler_errors(monkeypatch, exception, expected_name, expected_status):
    params = {"expression": "pn:EP1", "filter": ""}
    response = Response()

    monkeypatch.setattr(
        ificlaims,
        "IFIClaimsParser",
        lambda expression: SimpleNamespace(keywords_origin="ifi", keywords=[]),
    )
    monkeypatch.setattr(ificlaims, "keywords_to_response", Mock())
    monkeypatch.setattr(ificlaims, "request_to_options", lambda params, options: None)
    monkeypatch.setattr(ificlaims, "ificlaims_search", Mock(side_effect=exception))
    monkeypatch.setattr(ificlaims, "handle_generic_exception", lambda *args: "generic failure")

    with pytest.raises(ServiceError) as exc_info:
        ificlaims.ificlaims_published_data_search_handler(response, "client", params)
    assert exc_info.value.errors[0]["name"] == expected_name
    assert exc_info.value.status_code == expected_status


def test_search_handler_no_results(monkeypatch):
    params = {"expression": "pn:EP1", "filter": ""}
    response = Response()
    error = NoResultsException("none", data={"numbers": []})

    monkeypatch.setattr(
        ificlaims,
        "IFIClaimsParser",
        lambda expression: SimpleNamespace(keywords_origin="ifi", keywords=[]),
    )
    monkeypatch.setattr(ificlaims, "keywords_to_response", Mock())
    monkeypatch.setattr(ificlaims, "request_to_options", lambda params, options: None)
    monkeypatch.setattr(ificlaims, "ificlaims_search", Mock(side_effect=error))

    assert ificlaims.ificlaims_published_data_search_handler(response, "client", params) == {"numbers": []}
    assert response.status_code == 404


def test_crawl_handler(monkeypatch):
    params = {"expression": "pn:EP1", "chunksize": "10"}
    monkeypatch.setattr(ificlaims, "ificlaims_crawl", Mock(return_value="crawl"))

    assert ificlaims.ificlaims_published_data_crawl_handler("client", params) == "crawl"

    monkeypatch.setattr(ificlaims, "ificlaims_crawl", Mock(side_effect=RuntimeError("failed")))
    with pytest.raises(ServiceError) as exc_info:
        ificlaims.ificlaims_published_data_crawl_handler("client", params)
    assert exc_info.value.errors[0]["name"] == "crawl"
