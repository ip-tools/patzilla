# -*- coding: utf-8 -*-
import io
import uuid
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from starlette.exceptions import HTTPException

from patzilla.access.generic.exceptions import SearchException
from patzilla.access.uspto import image, pdf
from patzilla.access.uspto.ppubs import PpubsSessionError
from patzilla.access.uspto.pdf import (
    UsptoDocumentAccess,
    UsptoPdfReferenceType,
    UsptoPdfSection,
    document_viewer_url,
    document_pdf_url,
    fetch_pdf,
    fetch_png,
    fetch_url,
    get_page_url_by_patent_number,
    get_reference_type,
    png_url,
    url_to_pdf,
)


def patent_data(**overrides):
    """Build canned PPUBS page metadata."""
    data = {
        "imageLocation": "uspat/US/02/548/918",
        "pageCount": 3,
        "frontPageStart": 1,
        "frontPageEnd": 1,
        "drawingsStart": 2,
        "drawingsEnd": 2,
    }
    data.update(overrides)
    return data


def test_get_reference_type():
    """Test get reference type."""
    assert get_reference_type(SimpleNamespace(number="9317610")) == UsptoPdfReferenceType.PUBLICATION
    assert get_reference_type(SimpleNamespace(number=9317610)) == UsptoPdfReferenceType.PUBLICATION
    assert get_reference_type(SimpleNamespace(number=b"123456")) == UsptoPdfReferenceType.PUBLICATION
    assert get_reference_type(SimpleNamespace(number="20160105912")) == UsptoPdfReferenceType.APPLICATION

    with pytest.raises(ValueError):
        get_reference_type(None)
    with pytest.raises(ValueError):
        get_reference_type(SimpleNamespace(number=["not", "valid"]))
    with pytest.raises(ValueError):
        get_reference_type(SimpleNamespace())


def test_document_viewer_url(monkeypatch):
    """Test document viewer url."""
    monkeypatch.setattr(UsptoDocumentAccess, "get_page_url", lambda self: "https://images.example/1.tif")
    assert document_viewer_url("US9317610") == {
        "location": "https://images.example/1.tif",
        "origin": "USPTO",
    }


def test_url_to_pdf(monkeypatch):
    """Test url to pdf."""
    session = Mock()
    session.get.return_value = SimpleNamespace(status_code=200, content=b"image-data")
    convert = Mock(return_value=io.BytesIO(b"%PDF"))
    monkeypatch.setattr(pdf, "ppubs_session", session)
    monkeypatch.setattr(pdf, "to_pdf", convert)

    # Use a unique URL so the application object cache does not interfere.
    url = "https://images.example/{}".format(uuid.uuid4().hex)
    assert url_to_pdf(url) == b"%PDF"
    session.get.assert_called_once_with(url)
    image_stream = convert.call_args.args[0]
    assert image_stream.read() == b"image-data"


def test_url_to_pdf_not_found(monkeypatch):
    """Test missing page images are reported as 404."""
    session = Mock()
    session.get.return_value = SimpleNamespace(status_code=404, text="not found")
    monkeypatch.setattr(pdf, "ppubs_session", session)

    url = "https://images.example/{}".format(uuid.uuid4().hex)
    with pytest.raises(HTTPException) as exc_info:
        url_to_pdf(url)
    assert exc_info.value.status_code == 404
    assert "not found" in exc_info.value.detail


def test_url_to_pdf_rate_limited(monkeypatch):
    """Test rate limiting is reported as 503 and not cached."""
    session = Mock()
    session.get.return_value = SimpleNamespace(status_code=429, text="Too many requests")
    monkeypatch.setattr(pdf, "ppubs_session", session)

    url = "https://images.example/{}".format(uuid.uuid4().hex)
    with pytest.raises(HTTPException) as exc_info:
        url_to_pdf(url)
    assert exc_info.value.status_code == 503
    assert exc_info.value.headers == {"Cache-Control": "no-store"}
    assert "Rate limit" in exc_info.value.detail


def test_fetch_url(monkeypatch):
    """Test fetch url."""
    http = Mock()
    monkeypatch.setattr(pdf, "http", http)
    monkeypatch.setattr(pdf.socket, "gethostname", lambda: "testhost")

    # Use unique URLs so the application object cache does not interfere.
    suffix = uuid.uuid4().hex
    url = "https://example.org/{}".format(suffix)
    url_post = "https://example.org/{}/post".format(suffix)

    response = SimpleNamespace(status_code=200)
    http.get.return_value = response
    assert fetch_url(url) == response
    http.get.assert_called_once_with(url, timeout=pdf.DEFAULT_TIMEOUT)

    http.post.return_value = response
    assert fetch_url(url_post, method="post") == response

    http.get.return_value = SimpleNamespace(status_code=404)
    with pytest.raises(HTTPException) as exc_info:
        fetch_url("https://example.org/missing")
    assert exc_info.value.status_code == 404
    assert "not found" in exc_info.value.detail

    http.get.return_value = SimpleNamespace(status_code=500, text="upstream error")
    with pytest.raises(HTTPException) as exc_info:
        fetch_url("https://example.org/failing")
    assert exc_info.value.status_code == 503
    assert exc_info.value.headers == {"Cache-Control": "no-store"}
    assert "upstream error" in exc_info.value.detail


def test_uspto_document_access_inquire_images(monkeypatch):
    """Test uspto document access inquire images."""
    monkeypatch.setattr(pdf.ppubs_session, "get_session", lambda refresh=False: ("token", 1234))
    post = Mock()
    response = Mock()
    response.status_code = 200
    response.json.return_value = {"patents": [patent_data()]}
    post.return_value = response
    monkeypatch.setattr(pdf.ppubs_session, "post", post)

    access = UsptoDocumentAccess("US2548918")
    assert access.inquire_images() == {"patents": [patent_data()]}
    assert post.call_args.args[0] == "searches/searchWithBeFamily"
    assert post.call_args.kwargs["json"]["query"]["caseId"] == 1234
    assert '("2548918").pn.' in post.call_args.kwargs["json"]["query"]["q"]


def test_uspto_document_access_inquire_images_requires_case_id(monkeypatch):
    """Test a session without case identifier is rejected after one refresh."""
    calls = []

    def get_session(refresh=False):
        """Record session refreshes and yield a token-only session."""
        calls.append(refresh)
        return ("token", None)

    monkeypatch.setattr(pdf.ppubs_session, "get_session", get_session)

    with pytest.raises(PpubsSessionError, match="case identifier"):
        UsptoDocumentAccess("US2548918").inquire_images()
    assert calls == [False, True]


def test_uspto_document_access_inquire_images_refreshes_without_case_id(monkeypatch):
    """Test a token-only session is refreshed before searching."""
    calls = []

    def get_session(refresh=False):
        """Record session refreshes and provide a case identifier on renewal."""
        calls.append(refresh)
        return ("token-1", None) if not refresh else ("token-2", 1234)

    post = Mock()
    response = Mock()
    response.status_code = 200
    response.json.return_value = {"patents": [patent_data()]}
    post.return_value = response

    monkeypatch.setattr(pdf.ppubs_session, "get_session", get_session)
    monkeypatch.setattr(pdf.ppubs_session, "post", post)

    assert UsptoDocumentAccess("US2548918").inquire_images() == {"patents": [patent_data()]}
    assert calls == [False, True]


def test_uspto_document_access_inquire_images_invalid_document(monkeypatch):
    """Test uspto document access inquire images invalid document."""
    access = UsptoDocumentAccess("invalid")
    access.document = None
    assert access.inquire_images() is None


def test_uspto_document_access_inquire_images_logs_upstream_error(monkeypatch, caplog):
    """Test an upstream error payload is logged and returned."""
    monkeypatch.setattr(pdf.ppubs_session, "get_session", lambda refresh=False: ("token", 1234))
    post = Mock()
    response = Mock()
    response.status_code = 200
    response.json.return_value = {"error": "search failed", "patents": []}
    post.return_value = response
    monkeypatch.setattr(pdf.ppubs_session, "post", post)

    data = UsptoDocumentAccess("US2548918").inquire_images()

    assert data == {"error": "search failed", "patents": []}
    assert "search failed" in caplog.text


def test_uspto_document_access_inquire_images_202(monkeypatch):
    """Test uspto document access inquire images 202."""
    monkeypatch.setattr(pdf.ppubs_session, "get_session", lambda refresh=False: ("token", 1234))
    post = Mock()
    response = Mock()
    response.status_code = 202
    post.return_value = response
    monkeypatch.setattr(pdf.ppubs_session, "post", post)

    with pytest.raises(SearchException, match="Empty response"):
        UsptoDocumentAccess("US2548918").inquire_images()


def test_uspto_document_access_get_page_url(monkeypatch):
    """Test uspto document access get page url."""
    access = UsptoDocumentAccess("US2548918")
    assert access.get_page_url(page=0) is None

    monkeypatch.setattr(access, "inquire_images", lambda: {"patents": [patent_data()]})
    assert access.get_page_url(page=2) == (
        "https://ppubs.uspto.gov/api/image/convert"
        "?url=uspat/US/02/548/918/00000002.tif"
    )

    monkeypatch.setattr(access, "inquire_images", lambda: {"patents": []})
    with pytest.raises(HTTPException) as exc_info:
        access.get_page_url()
    assert exc_info.value.status_code == 404


def test_uspto_document_access_get_allpages_urls(monkeypatch):
    """Test uspto document access get allpages urls."""
    access = UsptoDocumentAccess("US2548918")
    monkeypatch.setattr(access, "inquire_images", lambda: {"patents": [patent_data(pageCount=2)]})
    assert access.get_allpages_urls() == [
        "https://ppubs.uspto.gov/api/image/convert?url=uspat/US/02/548/918/00000001.tif",
        "https://ppubs.uspto.gov/api/image/convert?url=uspat/US/02/548/918/00000002.tif",
    ]

    monkeypatch.setattr(access, "inquire_images", lambda: {"patents": []})
    with pytest.raises(HTTPException):
        access.get_allpages_urls()

    monkeypatch.setattr(access, "inquire_images", lambda: None)
    with pytest.raises(HTTPException):
        access.get_allpages_urls()


def test_uspto_document_access_pdf_index(monkeypatch):
    """Test uspto document access pdf index."""
    access = UsptoDocumentAccess("US2548918")
    monkeypatch.setattr(access, "inquire_images", lambda: {"patents": [patent_data()]})
    monkeypatch.setattr(access, "get_page_url", lambda page=1: "page-{}".format(page))

    index = access.pdf_index(include=[UsptoPdfSection.FRONT_PAGE, UsptoPdfSection.DRAWINGS])
    assert index == {
        UsptoPdfSection.FRONT_PAGE: "page-1",
        UsptoPdfSection.DRAWINGS: "page-2",
    }

    index = access.pdf_index()
    assert UsptoPdfSection.FRONT_PAGE in index
    assert UsptoPdfSection.CERT_REEXAMINATION in index

    monkeypatch.setattr(access, "inquire_images", lambda: {"patents": []})
    assert access.pdf_index() == {}


def test_get_image_url_and_helpers():
    """Test get image url and helpers."""
    assert pdf._get_image_url(patent_data(), page=3) == (
        "https://ppubs.uspto.gov/api/image/convert"
        "?url=uspat/US/02/548/918/00000003.tif"
    )
    assert get_page_url_by_patent_number("2548918", page=2) == (
        "https://ppubs.uspto.gov/api/image/convert"
        "?url=uspat/US/02/548/918/00000002.tif"
    )


def test_png_url(monkeypatch):
    """Test png url."""
    monkeypatch.setattr(
        UsptoDocumentAccess,
        "pdf_index",
        lambda self: {UsptoPdfSection.DRAWINGS: "https://images.example/2.tif"},
    )
    assert png_url("US2548918", section=UsptoPdfSection.DRAWINGS) == "https://images.example/2.tif"

    with pytest.raises(NotImplementedError):
        png_url("US2548918", section=UsptoPdfSection.FULL)

    assert png_url("") is None


def test_fetch_pdf(monkeypatch):
    """Test fetch pdf."""
    monkeypatch.setattr(pdf.ppubs_session, "fetch_pdf", lambda document: None)
    monkeypatch.setattr(
        UsptoDocumentAccess,
        "get_allpages_urls",
        lambda self: ["https://images.example/1.tif", "https://images.example/2.tif"],
    )
    monkeypatch.setattr(pdf, "url_to_pdf", lambda url: url.encode())
    monkeypatch.setattr(pdf, "pdf_join", lambda pages: b"".join(pages))

    assert fetch_pdf("US2548918") == b"https://images.example/1.tifhttps://images.example/2.tif"

    with pytest.raises(NotImplementedError):
        fetch_pdf("US2548918", section=UsptoPdfSection.DRAWINGS)


def test_fetch_pdf_direct(monkeypatch):
    """Test fetch pdf direct."""
    monkeypatch.setattr(pdf.ppubs_session, "fetch_pdf", lambda document: b"%PDF-direct")
    assert fetch_pdf("US12776232B2") == b"%PDF-direct"


def test_fetch_pdf_direct_failure_falls_back(monkeypatch):
    """Test fetch pdf direct failure falls back."""
    def fail(document):
        """Simulate an unavailable PPUBS service."""
        raise RuntimeError("PPUBS unavailable")

    monkeypatch.setattr(pdf.ppubs_session, "fetch_pdf", fail)
    monkeypatch.setattr(
        UsptoDocumentAccess,
        "get_allpages_urls",
        lambda self: ["https://images.example/1.tif"],
    )
    monkeypatch.setattr(pdf, "url_to_pdf", lambda url: b"%PDF-page")
    monkeypatch.setattr(pdf, "pdf_join", lambda pages: b"".join(pages))

    assert fetch_pdf("US2548918") == b"%PDF-page"


def test_document_pdf_url(monkeypatch):
    """Test document pdf url."""
    monkeypatch.setattr(
        pdf.ppubs_session,
        "get_pdf_url",
        lambda document: "https://ppubs.example/pdf/US-12776232-B2",
    )
    assert document_pdf_url("US12776232B2") == {
        "location": "https://ppubs.example/pdf/US-12776232-B2",
        "origin": "USPTO",
    }

    monkeypatch.setattr(pdf.ppubs_session, "get_pdf_url", lambda document: None)
    assert document_pdf_url("US2548918") is None


def test_fetch_first_drawing(monkeypatch):
    """Test the first drawing is fetched as a PNG for strings and numbers."""
    calls = []

    def fake_fetch_png(document_number, section):
        """Record the requested document and section."""
        calls.append((document_number, section))
        return b"PNG"

    monkeypatch.setattr(image, "fetch_png", fake_fetch_png)

    assert image.fetch_first_drawing("US2548918") == b"PNG"
    assert image.fetch_first_drawing(
        {"country": "US", "number": "2548918", "kind": ""}) == b"PNG"
    assert calls == [
        ("US2548918", UsptoPdfSection.DRAWINGS),
        ("US2548918", UsptoPdfSection.DRAWINGS),
    ]


def test_fetch_png(monkeypatch):
    """Test fetch png."""
    with pytest.raises(NotImplementedError):
        fetch_png("US2548918")

    monkeypatch.setattr(pdf, "png_url", lambda document, section: "https://images.example/2.tif")
    monkeypatch.setattr(
        pdf.ppubs_session,
        "get",
        lambda url: SimpleNamespace(status_code=200, content=b"PNG"),
    )
    assert fetch_png("US2548918", section=UsptoPdfSection.DRAWINGS) == b"PNG"
