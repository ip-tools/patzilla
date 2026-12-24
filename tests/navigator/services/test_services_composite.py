# -*- coding: utf-8 -*-
import io
from types import SimpleNamespace
from typing import Any, cast
from unittest.mock import Mock

import pytest
from fastapi import HTTPException
from fastapi.responses import RedirectResponse

from patzilla.access.generic.exceptions import ServiceError
from patzilla.navigator.services import composite


def test_drawing_handler(monkeypatch):
    payload = io.BytesIO(b"PNG")
    monkeypatch.setattr(composite, "get_drawing_png", lambda client, patent, page, kind: payload)

    response = composite.drawing_handler("EP666666", client="client")
    assert response.body == b"PNG"
    assert response.media_type == "image/png"


def test_drawing_handler_invalid_page():
    """Verify invalid drawing pages return a structured 400 error."""
    with pytest.raises(ServiceError) as exc_info:
        composite.drawing_handler("EP666666", client="client", page=0)

    assert exc_info.value.status_code == 400
    assert exc_info.value.errors == [
        {
            "location": "ops-image",
            "name": "page",
            "description": "range must be a positive integer; got 0",
        }
    ]


def test_pdf_handler(monkeypatch):
    state = cast(Any, SimpleNamespace(client=Mock(return_value="ops-client")))
    monkeypatch.setattr(composite, "pdf_serve_single", lambda client, patent: ("single", patent))
    monkeypatch.setattr(composite, "pdf_serve_multi", lambda client, patent: ("multi", patent))

    user = cast(Any, "user")
    vendor = cast(Any, "vendor")
    assert composite.pdf_handler("EP666666", state, user, vendor) == ("single", "EP666666")
    assert composite.pdf_handler("EP1,EP2", state, user, vendor) == ("multi", "EP1,EP2")


def test_pdf_serve_single_pdf(monkeypatch):
    monkeypatch.setattr(
        composite,
        "pdf_universal",
        lambda client, patent: SimpleNamespace(pdf=b"%PDF", datasource="ops", meta={}),
    )
    response = composite.pdf_serve_single("client", "EP666666")
    assert response.body == b"%PDF"
    assert response.media_type == "application/pdf"
    assert response.headers["x-pdf-source"] == "ops"


def test_pdf_serve_single_redirect(monkeypatch):
    monkeypatch.setattr(
        composite,
        "pdf_universal",
        lambda client, patent: SimpleNamespace(pdf=None, datasource=None, meta={"location": "https://example.org"}),
    )
    response = composite.pdf_serve_single("client", "EP666666")
    assert isinstance(response, RedirectResponse)
    assert response.status_code == 307


def test_pdf_serve_single_missing(monkeypatch):
    monkeypatch.setattr(
        composite,
        "pdf_universal",
        lambda client, patent: SimpleNamespace(pdf=None, datasource=None, meta={}),
    )
    with pytest.raises(HTTPException) as exc_info:
        composite.pdf_serve_single("client", "EP666666")
    assert exc_info.value.status_code == 404


def test_pdf_serve_multi(monkeypatch):
    monkeypatch.setattr(composite, "pdf_ziparchive", lambda client, patents: {"zip": b"zip-data"})
    monkeypatch.setattr(composite, "now", lambda: __import__("datetime").datetime(2024, 6, 15, 12, 30, 0))

    response = composite.pdf_serve_multi("client", "EP1, EP2")
    assert response.body == b"zip-data"
    assert response.media_type == "application/zip"
    assert "ip-navigator-collection-pdf_2024-06-15_12-30-00.zip" in response.headers["content-disposition"]
