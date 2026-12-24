# -*- coding: utf-8 -*-
import pytest
from beaker.cache import cache_regions
from starlette.exceptions import HTTPException

from patzilla.access import drawing
from patzilla.access.generic.exceptions import ServiceError


cache_regions.setdefault("longer", {"type": "memory", "expire": 60})


def test_get_drawing_png_from_ops(monkeypatch):
    monkeypatch.setattr(drawing, "get_ops_image", lambda client, document, page, kind, format: b"tiff")
    monkeypatch.setattr(drawing, "to_png", lambda stream: b"PNG:" + stream.read())

    assert drawing.get_drawing_png("client", "EP666666", 1, "FullDocumentDrawing") == b"PNG:tiff"


def test_get_drawing_png_rejects_non_positive_page_before_cache(monkeypatch):
    """Verify non-positive drawing pages fail before cached lookup."""
    def fail(*args, **kwargs):
        """Raise when cache or upstream lookup is attempted."""
        raise AssertionError("cache or OPS lookup must not run for invalid pages")

    monkeypatch.setattr(drawing, "get_ops_image", fail)

    with pytest.raises(ServiceError) as exc_info:
        drawing.get_drawing_png("client", "EP666666", 0, "drawing")

    assert exc_info.value.status_code == 400


def test_get_drawing_png_falls_back_to_uspto(monkeypatch):
    def ops_failure(client, document, page, kind, format):
        raise HTTPException(404, "not found at OPS")

    monkeypatch.setattr(drawing, "get_ops_image", ops_failure)
    monkeypatch.setattr(drawing, "get_uspto_image_cached", lambda document: b"uspto")
    monkeypatch.setattr(drawing, "to_png", lambda stream: b"PNG:" + stream.read())

    assert drawing.get_drawing_png("client", "US9317610", 1, "drawing") == b"PNG:uspto"


def test_get_drawing_png_falls_back_to_cipo(monkeypatch):
    def ops_failure(client, document, page, kind, format):
        raise HTTPException(404, "not found at OPS")

    monkeypatch.setattr(drawing, "get_ops_image", ops_failure)
    monkeypatch.setattr(drawing, "get_cipo_image_cached", lambda document: b"cipo")
    monkeypatch.setattr(drawing, "to_png", lambda stream: b"PNG:" + stream.read())

    assert drawing.get_drawing_png("client", "CA141597", 1, "drawing") == b"PNG:cipo"


def test_get_drawing_png_passes_through_cipo_upstream_errors(monkeypatch):
    def ops_failure(client, document, page, kind, format):
        raise HTTPException(404, "not found at OPS")

    def cipo_failure(document):
        raise HTTPException(503, "CIPO rate limit reached", headers={"Cache-Control": "no-store"})

    monkeypatch.setattr(drawing, "get_ops_image", ops_failure)
    monkeypatch.setattr(drawing, "get_cipo_image_cached", cipo_failure)

    with pytest.raises(HTTPException) as exc_info:
        drawing.get_drawing_png("client", "CA13774A", 1, "drawing")
    assert exc_info.value.status_code == 503
    assert exc_info.value.headers == {"Cache-Control": "no-store"}


def test_get_drawing_png_passes_through_non_404_errors(monkeypatch):
    def ops_failure(client, document, page, kind, format):
        raise HTTPException(500, "upstream offline")

    monkeypatch.setattr(drawing, "get_ops_image", ops_failure)

    with pytest.raises(HTTPException) as exc_info:
        drawing.get_drawing_png("client", "EP666666", 1, "drawing")
    assert exc_info.value.status_code == 500


def test_get_drawing_png_passes_through_other_countries(monkeypatch):
    def ops_failure(client, document, page, kind, format):
        raise HTTPException(404, "not found at OPS")

    monkeypatch.setattr(drawing, "get_ops_image", ops_failure)

    with pytest.raises(HTTPException) as exc_info:
        drawing.get_drawing_png("client", "DE19630877", 1, "drawing")
    assert exc_info.value.status_code == 404


@pytest.mark.parametrize("country", ["US", "CA"])
def test_get_drawing_png_fallback_without_payload(monkeypatch, country):
    def ops_failure(client, document, page, kind, format):
        raise HTTPException(404, "not found at OPS")

    def no_payload(document):
        raise drawing.PayloadEmpty("No payload")

    monkeypatch.setattr(drawing, "get_ops_image", ops_failure)
    monkeypatch.setattr(drawing, "get_uspto_image_cached", no_payload)
    monkeypatch.setattr(drawing, "get_cipo_image_cached", no_payload)

    document = "US9999999" if country == "US" else "CA9999999"
    with pytest.raises(HTTPException) as exc_info:
        drawing.get_drawing_png("client", document, 1, "drawing")
    assert exc_info.value.status_code == 404
    assert country in exc_info.value.detail


def test_get_drawing_png_without_payload(monkeypatch):
    monkeypatch.setattr(drawing, "get_ops_image", lambda *args: b"")
    with pytest.raises(HTTPException) as exc_info:
        drawing.get_drawing_png("client", "EP666666", 1, "drawing")
    assert exc_info.value.status_code == 404
    assert "No image available" in exc_info.value.detail


def test_get_uspto_image_cached(monkeypatch):
    monkeypatch.setattr(drawing, "get_uspto_image", lambda document: b"payload")
    assert drawing.get_uspto_image_cached("US-1") == b"payload"

    monkeypatch.setattr(drawing, "get_uspto_image", lambda document: None)
    with pytest.raises(drawing.PayloadEmpty):
        drawing.get_uspto_image_cached("US-2")


def test_get_cipo_image_cached(monkeypatch):
    monkeypatch.setattr(drawing, "get_cipo_image", lambda document: b"payload")
    assert drawing.get_cipo_image_cached("CA-1") == b"payload"

    monkeypatch.setattr(drawing, "get_cipo_image", lambda document: None)
    with pytest.raises(drawing.PayloadEmpty):
        drawing.get_cipo_image_cached("CA-2")
