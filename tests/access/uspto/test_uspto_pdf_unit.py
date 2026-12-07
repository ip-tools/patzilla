# -*- coding: utf-8 -*-
import io
from types import SimpleNamespace
from unittest.mock import Mock
from uuid import uuid4

import pytest
from starlette.exceptions import HTTPException

from patzilla.access.generic.exceptions import SearchException
from patzilla.access.uspto import pdf
from patzilla.access.uspto.pdf import (
    UsptoDocumentAccess,
    UsptoPdfReferenceType,
    UsptoPdfSection,
    document_viewer_url,
    fetch_pdf,
    fetch_png,
    fetch_url,
    get_page_url_by_patent_number,
    get_reference_type,
    png_url,
    url_to_pdf,
)


def patent_data(**overrides):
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
    monkeypatch.setattr(UsptoDocumentAccess, "get_page_url", lambda self: "https://images.example/1.tif")
    assert document_viewer_url("US9317610") == {
        "location": "https://images.example/1.tif",
        "origin": "USPTO",
    }


def test_url_to_pdf(monkeypatch):
    url = "https://images.example/{}".format(uuid4())
    session = Mock()
    session.get.return_value = SimpleNamespace(status_code=200, content=b"image-data")
    convert = Mock(return_value=io.BytesIO(b"%PDF"))
    monkeypatch.setattr(pdf, "ppubs", session)
    monkeypatch.setattr(pdf, "to_pdf", convert)

    assert url_to_pdf(url) == b"%PDF"
    session.get.assert_called_once_with(url)
    image_stream = convert.call_args.args[0]
    assert isinstance(image_stream, io.BytesIO)
    assert image_stream.read() == b"image-data"


def test_url_to_pdf_failure(monkeypatch):
    url = "https://images.example/{}".format(uuid4())
    session = Mock()
    session.get.return_value = SimpleNamespace(status_code=404, text="not found")
    monkeypatch.setattr(pdf, "ppubs", session)

    with pytest.raises(HTTPException) as exc_info:
        url_to_pdf(url)
    assert exc_info.value.status_code == 404
    assert "not found" in exc_info.value.detail


def test_url_to_pdf_rate_limited(monkeypatch):
    url = "https://images.example/{}".format(uuid4())
    session = Mock()
    session.get.return_value = SimpleNamespace(status_code=429, text="Too many requests")
    monkeypatch.setattr(pdf, "ppubs", session)

    with pytest.raises(HTTPException) as exc_info:
        url_to_pdf(url)
    assert exc_info.value.status_code == 503
    assert (exc_info.value.headers or {}).get("Cache-Control") == "no-store"
    assert "Rate limit" in exc_info.value.detail


def test_fetch_url(monkeypatch):
    http = Mock()
    monkeypatch.setattr(pdf, "http", http)
    monkeypatch.setattr(pdf.socket, "gethostname", lambda: "testhost")

    url = "https://example.org/{}".format(uuid4())
    response = SimpleNamespace(status_code=200)
    http.get.return_value = response
    assert fetch_url(url) is response
    http.get.assert_called_once_with(url, timeout=pdf.DEFAULT_TIMEOUT)

    http.post.return_value = response
    url_post = "https://example.org/{}".format(uuid4())
    assert fetch_url(url_post, method="post") is response

    url_missing = "https://example.org/{}".format(uuid4())
    http.get.return_value = SimpleNamespace(status_code=404)
    with pytest.raises(HTTPException) as exc_info:
        fetch_url(url_missing)
    assert exc_info.value.status_code == 404
    assert "not found" in exc_info.value.detail

    url_failing = "https://example.org/{}".format(uuid4())
    http.get.return_value = SimpleNamespace(status_code=500, text="upstream error")
    with pytest.raises(HTTPException) as exc_info:
        fetch_url(url_failing)
    assert exc_info.value.status_code == 503
    assert "upstream error" in exc_info.value.detail


def test_uspto_document_access_inquire_images(monkeypatch):
    session = Mock()
    session.ensure_session.return_value = SimpleNamespace(case_id=42)
    session.post.return_value = Mock(status_code=200, json=Mock(return_value={"patents": [patent_data()]}))
    monkeypatch.setattr(pdf, "ppubs", session)

    access = UsptoDocumentAccess("US2548918")
    assert access.inquire_images() == {"patents": [patent_data()]}
    assert session.post.call_args.args[0] == "searches/searchWithBeFamily"
    assert session.post.call_args.kwargs["json"]["query"]["caseId"] == 42
    assert '("2548918").pn.' in session.post.call_args.kwargs["json"]["query"]["q"]


def test_uspto_document_access_inquire_images_invalid_document(monkeypatch):
    access = UsptoDocumentAccess("invalid")
    access.document = None
    assert access.inquire_images() is None


def test_uspto_document_access_inquire_images_202(monkeypatch):
    session = Mock()
    session.ensure_session.return_value = SimpleNamespace(case_id=42)
    session.post.return_value = Mock(status_code=202)
    monkeypatch.setattr(pdf, "ppubs", session)

    with pytest.raises(SearchException, match="Empty response"):
        UsptoDocumentAccess("US2548918").inquire_images()


def test_uspto_document_access_get_page_url(monkeypatch):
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
    assert pdf._get_image_url(patent_data(), page=3) == (
        "https://ppubs.uspto.gov/api/image/convert"
        "?url=uspat/US/02/548/918/00000003.tif"
    )
    assert get_page_url_by_patent_number("2548918", page=2) == (
        "https://ppubs.uspto.gov/api/image/convert"
        "?url=uspat/US/02/548/918/00000002.tif"
    )


def test_png_url(monkeypatch):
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


def test_fetch_png(monkeypatch):
    with pytest.raises(NotImplementedError):
        fetch_png("US2548918")

    session = Mock()
    session.get.return_value = SimpleNamespace(status_code=200, content=b"PNG")
    monkeypatch.setattr(pdf, "ppubs", session)
    monkeypatch.setattr(pdf, "png_url", lambda document, section: "https://images.example/2.tif")
    assert fetch_png("US2548918", section=UsptoPdfSection.DRAWINGS) == b"PNG"
    session.get.assert_called_once_with("https://images.example/2.tif")


class TestPpubsSession:

    def test_login(self):
        session = pdf.PpubsSession(base_url="https://ppubs.example/api")
        session.http = Mock()
        response = Mock(status_code=200, headers={"x-access-token": "token-42"})
        response.json.return_value = {"userCase": {"caseId": 17}}
        session.http.post.return_value = response

        session.ensure_session()

        assert session.access_token == "token-42"
        assert session.case_id == 17
        session.http.post.assert_called_once_with(
            "https://ppubs.example/api/users/me/session", json={}, timeout=pdf.DEFAULT_TIMEOUT)

    def test_login_without_token(self):
        session = pdf.PpubsSession(base_url="https://ppubs.example/api")
        session.http = Mock()
        session.http.post.return_value = Mock(status_code=200, headers={})

        with pytest.raises(SearchException, match="No access token"):
            session.ensure_session()

    def test_login_failure(self):
        session = pdf.PpubsSession(base_url="https://ppubs.example/api")
        session.http = Mock()
        session.http.post.return_value = Mock(status_code=500, text="upstream error")

        with pytest.raises(HTTPException, match="upstream error"):
            session.ensure_session()

    def test_authorize_url(self):
        session = pdf.PpubsSession(base_url="https://ppubs.example/api")
        session.access_token = "token-42"
        session.case_id = 17

        assert session.authorize_url("https://example.org/image?a=b") == (
            "https://example.org/image?a=b&requestToken=token-42")
        assert session.authorize_url("image/convert?url=uspat/US/02/548/918/00000001.tif") == (
            "image/convert?url=uspat/US/02/548/918/00000001.tif&requestToken=token-42")

    def test_get_authorizes_url(self):
        session = pdf.PpubsSession(base_url="https://ppubs.example/api")
        session.http = Mock()
        session.access_token = "token-42"
        session.case_id = 17
        session.http.request.return_value = Mock(status_code=200)

        session.get("image/convert?url=uspat/US/02/548/918/00000001.tif")

        session.http.request.assert_called_once_with(
            "get",
            "https://ppubs.example/api/image/convert?"
            "url=uspat/US/02/548/918/00000001.tif&requestToken=token-42",
            headers={"x-access-token": "token-42"},
            timeout=pdf.DEFAULT_TIMEOUT,
        )

    def test_request_sets_defaults(self):
        session = pdf.PpubsSession(base_url="https://ppubs.example/api")
        session.http = Mock()
        session.access_token = "token-42"
        session.case_id = 17
        session.http.request.return_value = Mock(status_code=200)

        response = session.post("searches/searchWithBeFamily", json={"query": "x"})

        assert response.status_code == 200
        session.http.request.assert_called_once_with(
            "post",
            "https://ppubs.example/api/searches/searchWithBeFamily",
            json={"query": "x"},
            headers={"x-access-token": "token-42"},
            timeout=pdf.DEFAULT_TIMEOUT,
        )

    def test_request_renews_expired_session(self):
        session = pdf.PpubsSession(base_url="https://ppubs.example/api")
        session.http = Mock()
        session.access_token = "expired"
        session.case_id = 17
        session.http.request.side_effect = [Mock(status_code=401), Mock(status_code=200)]

        def login():
            session.access_token = "fresh"
            return session

        session.login = Mock(side_effect=login)

        response = session.get("searches/searchWithBeFamily")

        assert response.status_code == 200
        session.login.assert_called_once_with()
        assert [call.args[1] for call in session.http.request.call_args_list] == [
            "https://ppubs.example/api/searches/searchWithBeFamily?requestToken=expired",
            "https://ppubs.example/api/searches/searchWithBeFamily?requestToken=fresh",
        ]

    def test_request_gives_up_after_renewal(self):
        session = pdf.PpubsSession(base_url="https://ppubs.example/api")
        session.http = Mock()
        session.access_token = "expired"
        session.case_id = 17
        session.http.request.return_value = Mock(status_code=401)
        session.login = Mock(side_effect=lambda: session)

        response = session.get("searches/searchWithBeFamily")

        assert response.status_code == 401
        assert session.http.request.call_count == 2

