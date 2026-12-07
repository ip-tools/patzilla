# -*- coding: utf-8 -*-
import requests

from patzilla.access.uspto.ppubs import (
    PpubsSession,
    build_pdf_url,
    document_candidates,
)


class FakeResponse:
    def __init__(self, status_code=200, content=b"", headers=None):
        self.status_code = status_code
        self.content = content
        self.headers = headers or {}

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError("status={}".format(self.status_code))


class FakeHttp:
    def __init__(self, post_responses=None, get_responses=None):
        self.headers = {}
        self.post_responses = list(post_responses or [])
        self.get_responses = list(get_responses or [])
        self.post_calls = []
        self.get_calls = []

    def post(self, url, **kwargs):
        self.post_calls.append((url, kwargs))
        return self.post_responses.pop(0)

    def get(self, url, **kwargs):
        self.get_calls.append((url, kwargs))
        return self.get_responses.pop(0)


def token_response(token="token-1"):
    return FakeResponse(headers={"x-access-token": token})


def pdf_response(content=b"%PDF-1.2"):
    return FakeResponse(content=content)


def make_session(http, **kwargs):
    kwargs.setdefault("clock", lambda: 1000.0)
    kwargs.setdefault("sleep", lambda seconds: None)
    kwargs.setdefault("request_interval", 0)
    return PpubsSession(http=http, **kwargs)


def test_build_pdf_url():
    assert build_pdf_url("US-12776232-B2", "USPAT", "token") == (
        "https://ppubs.uspto.gov/api/pdf/downloadPdf/US-12776232-B2"
        "?source=USPAT&requestToken=token"
    )


def test_document_candidates_grant():
    assert document_candidates("US12776232B2") == [("USPAT", "US-12776232-B2")]
    assert document_candidates("US-D1158201-S") == [("USPAT", "US-D1158201-S")]
    assert document_candidates("USD1158201S") == [("USPAT", "US-D1158201-S")]


def test_document_candidates_default_kinds():
    assert document_candidates("US11646472") == [
        ("USPAT", "US-11646472-B2"),
        ("USPAT", "US-11646472-B1"),
        ("USPAT", "US-11646472-B"),
    ]
    assert document_candidates("USPP34567")[0] == ("USPAT", "US-PP34567-P2")


def test_document_candidates_application():
    assert document_candidates("US20140071638A1") == [
        ("US-PGPUB", "US-20140071638-A1"),
    ]
    assert document_candidates("US-20140071638") == [
        ("US-PGPUB", "US-20140071638-A1"),
    ]


def test_document_candidates_foreign():
    assert document_candidates("EP666666") == []


def test_session_token_is_cached():
    http = FakeHttp(post_responses=[token_response()])
    session = make_session(http)

    assert session.get_token() == "token-1"
    assert session.get_token() == "token-1"
    assert len(http.post_calls) == 1
    assert http.post_calls[0][0] == "https://ppubs.uspto.gov/api/users/me/session"
    assert http.post_calls[0][1]["data"] == "-1"


def test_session_token_refresh():
    http = FakeHttp(post_responses=[token_response("token-1"), token_response("token-2")])
    session = make_session(http)

    assert session.get_token() == "token-1"
    assert session.get_token(refresh=True) == "token-2"
    assert len(http.post_calls) == 2


def test_session_fetch_pdf_success():
    http = FakeHttp(post_responses=[token_response()], get_responses=[pdf_response()])
    session = make_session(http)

    assert session.fetch_pdf("US12776232B2") == b"%PDF-1.2"
    assert len(http.get_calls) == 1
    assert http.get_calls[0][0] == (
        "https://ppubs.uspto.gov/api/pdf/downloadPdf/US-12776232-B2"
        "?source=USPAT&requestToken=token-1"
    )


def test_session_fetch_pdf_falls_back_to_next_kind():
    http = FakeHttp(
        post_responses=[token_response()],
        get_responses=[FakeResponse(status_code=404), pdf_response()],
    )
    session = make_session(http)

    assert session.fetch_pdf("US11646472") == b"%PDF-1.2"
    assert "US-11646472-B2" in http.get_calls[0][0]
    assert "US-11646472-B1" in http.get_calls[1][0]


def test_session_fetch_pdf_refreshes_token():
    http = FakeHttp(
        post_responses=[token_response("token-1"), token_response("token-2")],
        get_responses=[FakeResponse(status_code=401), pdf_response()],
    )
    session = make_session(http)

    assert session.fetch_pdf("US12776232B2") == b"%PDF-1.2"
    assert "requestToken=token-1" in http.get_calls[0][0]
    assert "requestToken=token-2" in http.get_calls[1][0]
    assert len(http.post_calls) == 2


def test_session_fetch_pdf_retries_rate_limit():
    http = FakeHttp(
        post_responses=[token_response()],
        get_responses=[FakeResponse(status_code=429, headers={"Retry-After": "1"}), pdf_response()],
    )
    sleeps = []
    session = make_session(http, sleep=sleeps.append)

    assert session.fetch_pdf("US12776232B2") == b"%PDF-1.2"
    assert sleeps == [1.0]


def test_session_fetch_pdf_rejects_non_pdf():
    http = FakeHttp(
        post_responses=[token_response()],
        get_responses=[FakeResponse(content=b"<html>not a pdf</html>")],
    )
    session = make_session(http)

    assert session.fetch_pdf("US12776232B2") is None


def test_session_get_pdf_url():
    http = FakeHttp(post_responses=[token_response()])
    session = make_session(http)
    assert session.get_pdf_url("US12776232B2") == (
        "https://ppubs.uspto.gov/api/pdf/downloadPdf/US-12776232-B2"
        "?source=USPAT&requestToken=token-1"
    )
