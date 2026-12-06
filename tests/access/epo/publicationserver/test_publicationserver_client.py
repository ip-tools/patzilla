# -*- coding: utf-8 -*-
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from starlette.exceptions import HTTPException

from patzilla.access.epo.publicationserver import client


def test_fetch_pdf_success(monkeypatch):
    response = SimpleNamespace(
        status_code=200,
        headers={"Content-Type": "application/pdf"},
        content=b"%PDF-document",
    )
    get = Mock(return_value=response)
    monkeypatch.setattr(client.requests, "get", get)

    assert client.fetch_pdf.__wrapped__("EP666666A2") == b"%PDF-document"
    assert get.call_args.args[0].startswith("https://data.epo.org/publication-server/pdf-document")
    assert get.call_args.kwargs["headers"]


def test_fetch_pdf_wrong_content_type(monkeypatch):
    response = SimpleNamespace(
        status_code=200,
        headers={"Content-Type": "text/html"},
        content=b"<html/>",
    )
    monkeypatch.setattr(client.requests, "get", Mock(return_value=response))

    with pytest.raises(HTTPException) as exc_info:
        client.fetch_pdf.__wrapped__("EP666667A2")
    assert exc_info.value.status_code == 404
    assert "No PDF document" in exc_info.value.detail


def test_fetch_pdf_not_found(monkeypatch):
    response = SimpleNamespace(status_code=404, headers={}, content=b"")
    monkeypatch.setattr(client.requests, "get", Mock(return_value=response))

    with pytest.raises(HTTPException) as exc_info:
        client.fetch_pdf.__wrapped__("EP666668A2")
    assert exc_info.value.status_code == 404
    assert "No document found" in exc_info.value.detail
