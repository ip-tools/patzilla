# -*- coding: utf-8 -*-
import pytest
import requests

from patzilla.access.uspto import ppubs
from patzilla.access.uspto.ppubs import (
    PpubsRateLimitError,
    PpubsSession,
    PpubsSessionError,
    build_pdf_url,
    document_candidates,
)


class FakeResponse:
    """Minimal stand-in for a requests response."""
    def __init__(self, status_code=200, content=b"", headers=None, json_data=None):
        """Initialize the test double."""
        self.status_code = status_code
        self.content = content
        self.headers = headers or {}
        self.json_data = json_data

    def raise_for_status(self):
        """Raise HTTPError for error responses."""
        if self.status_code >= 400:
            raise requests.HTTPError("status={}".format(self.status_code))

    def json(self):
        """Return the canned JSON body."""
        if self.json_data is None:
            raise ValueError("no JSON body")
        return self.json_data


class FakeHttp:
    """Minimal stand-in for a requests session."""
    def __init__(self, post_responses=None, get_responses=None):
        """Initialize the test double."""
        self.headers = {}
        self.post_responses = list(post_responses or [])
        self.get_responses = list(get_responses or [])
        self.post_calls = []
        self.get_calls = []
        self.request_calls = []

    def request(self, method, url, **kwargs):
        """Record and dispatch a canned request response."""
        self.request_calls.append((method, url, kwargs))
        return getattr(self, method)(url, **kwargs)

    def post(self, url, **kwargs):
        """Record and return a canned POST response."""
        self.post_calls.append((url, kwargs))
        return self.post_responses.pop(0)

    def get(self, url, **kwargs):
        """Record and return a canned GET response."""
        self.get_calls.append((url, kwargs))
        return self.get_responses.pop(0)


def token_response(token="token-1", case_id=1234):
    """Build a session response carrying an access token and a case identifier."""
    return FakeResponse(
        headers={"x-access-token": token},
        json_data={"userCase": {"caseId": case_id}},
    )


def pdf_response(content=b"%PDF-1.2"):
    """Build a PDF response."""
    return FakeResponse(content=content)


def make_session(http, **kwargs):
    """Build a PPUBS session with test doubles and no delays."""
    kwargs.setdefault("clock", lambda: 1000.0)
    kwargs.setdefault("sleep", lambda seconds: None)
    kwargs.setdefault("request_interval", 0)
    return PpubsSession(http=http, **kwargs)


def test_build_pdf_url():
    """Test build pdf url."""
    assert build_pdf_url("US-12776232-B2", "USPAT", "token") == (
        "https://ppubs.uspto.gov/api/pdf/downloadPdf/US-12776232-B2"
        "?source=USPAT&requestToken=token"
    )


def test_document_candidates_grant():
    """Test document candidates grant."""
    assert document_candidates("US12776232B2") == [("USPAT", "US-12776232-B2")]
    assert document_candidates("US-D1158201-S") == [("USPAT", "US-D1158201-S")]
    assert document_candidates("USD1158201S") == [("USPAT", "US-D1158201-S")]


def test_document_candidates_default_kinds():
    """Test document candidates default kinds."""
    assert document_candidates("US11646472") == [
        ("USPAT", "US-11646472-B2"),
        ("USPAT", "US-11646472-B1"),
        ("USPAT", "US-11646472-B"),
    ]
    assert document_candidates("USPP34567")[0] == ("USPAT", "US-PP34567-P2")


def test_document_candidates_application():
    """Test document candidates application."""
    assert document_candidates("US20140071638A1") == [
        ("US-PGPUB", "US-20140071638-A1"),
    ]
    assert document_candidates("US-20140071638") == [
        ("US-PGPUB", "US-20140071638-A1"),
    ]


def test_document_candidates_foreign():
    """Test document candidates foreign."""
    assert document_candidates("EP666666") == []


def test_document_candidates_special_kinds():
    """Test default kind codes for design, plant, reissue, and statutory patents."""
    assert document_candidates("USD1158201") == [("USPAT", "US-D1158201-S")]
    assert document_candidates("USPP34567") == [
        ("USPAT", "US-PP34567-P2"),
        ("USPAT", "US-PP34567-P3"),
        ("USPAT", "US-PP34567-P1"),
    ]
    assert document_candidates("USRE12345") == [("USPAT", "US-RE12345-E")]
    assert document_candidates("USH1234") == [("USPAT", "US-H1234-H")]


def test_document_candidates_without_number(monkeypatch):
    """Test documents without a number yield no candidates."""
    monkeypatch.setattr(ppubs, "split_patent_number", lambda document: {"country": "US", "number": ""})
    assert document_candidates("US") == []


def test_session_token_is_cached():
    """Test session token is cached."""
    http = FakeHttp(post_responses=[token_response()])
    session = make_session(http)

    assert session.get_token() == "token-1"
    assert session.get_token() == "token-1"
    assert len(http.post_calls) == 1
    assert http.post_calls[0][0] == "https://ppubs.uspto.gov/api/users/me/session"
    assert http.post_calls[0][1]["data"] == "-1"


def test_session_token_refresh():
    """Test session token refresh."""
    http = FakeHttp(post_responses=[token_response("token-1"), token_response("token-2")])
    session = make_session(http)

    assert session.get_token() == "token-1"
    assert session.get_token(refresh=True) == "token-2"
    assert len(http.post_calls) == 2


def test_session_returns_case_id():
    """Test the session yields the case identifier handed out by PPUBS."""
    http = FakeHttp(post_responses=[token_response()])
    session = make_session(http)

    assert session.get_session() == ("token-1", 1234)
    assert session.get_token() == "token-1"
    assert len(http.post_calls) == 1


def test_session_case_id_is_optional():
    """Test sessions without a case identifier still provide a token."""
    http = FakeHttp(post_responses=[FakeResponse(headers={"x-access-token": "token-1"})])
    session = make_session(http)

    assert session.get_session() == ("token-1", None)


def test_request_authenticates_and_authorizes():
    """Test authenticated requests carry both the token header and parameter."""
    http = FakeHttp(post_responses=[token_response()], get_responses=[pdf_response()])
    session = make_session(http)

    response = session.get("searches/searchWithBeFamily")

    assert response.status_code == 200
    method, url, kwargs = http.request_calls[0]
    assert method == "get"
    assert url == "https://ppubs.uspto.gov/api/searches/searchWithBeFamily?requestToken=token-1"
    assert kwargs["headers"]["x-access-token"] == "token-1"
    assert kwargs["timeout"] == ppubs.DEFAULT_TIMEOUT


def test_request_keeps_absolute_urls():
    """Test absolute image URLs only gain the request token."""
    http = FakeHttp(post_responses=[token_response()], get_responses=[pdf_response()])
    session = make_session(http)
    url = "https://ppubs.uspto.gov/api/image/convert?url=uspat/US/02/548/918/00000001.tif"

    session.get(url)

    assert http.request_calls[0][1] == url + "&requestToken=token-1"


def test_request_refreshes_expired_session():
    """Test an unauthorized response renews the session and retries."""
    http = FakeHttp(
        post_responses=[token_response("token-1"), token_response("token-2")],
        get_responses=[FakeResponse(status_code=401), pdf_response()],
    )
    session = make_session(http)

    response = session.get("searches/searchWithBeFamily")

    assert response.status_code == 200
    assert "requestToken=token-1" in http.request_calls[0][1]
    assert "requestToken=token-2" in http.request_calls[1][1]
    assert len(http.post_calls) == 2


def test_request_gives_up_after_unauthorized():
    """Test repeated authorization failures are returned to the caller."""
    http = FakeHttp(
        post_responses=[token_response("token-1"), token_response("token-2")],
        get_responses=[FakeResponse(status_code=401), FakeResponse(status_code=401)],
    )
    session = make_session(http)

    assert session.get("searches/searchWithBeFamily").status_code == 401
    assert len(http.post_calls) == 2


def test_session_fetch_pdf_success():
    """Test session fetch pdf success."""
    http = FakeHttp(post_responses=[token_response()], get_responses=[pdf_response()])
    session = make_session(http)

    assert session.fetch_pdf("US12776232B2") == b"%PDF-1.2"
    assert len(http.get_calls) == 1
    assert http.get_calls[0][0] == (
        "https://ppubs.uspto.gov/api/pdf/downloadPdf/US-12776232-B2"
        "?source=USPAT&requestToken=token-1"
    )


def test_session_fetch_pdf_falls_back_to_next_kind():
    """Test session fetch pdf falls back to next kind."""
    http = FakeHttp(
        post_responses=[token_response()],
        get_responses=[FakeResponse(status_code=404), pdf_response()],
    )
    session = make_session(http)

    assert session.fetch_pdf("US11646472") == b"%PDF-1.2"
    assert "US-11646472-B2" in http.get_calls[0][0]
    assert "US-11646472-B1" in http.get_calls[1][0]


def test_session_fetch_pdf_refreshes_token():
    """Test session fetch pdf refreshes token."""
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
    """Test session fetch pdf retries rate limit."""
    http = FakeHttp(
        post_responses=[token_response()],
        get_responses=[FakeResponse(status_code=429, headers={"Retry-After": "1"}), pdf_response()],
    )
    sleeps = []
    session = make_session(http, sleep=sleeps.append)

    assert session.fetch_pdf("US12776232B2") == b"%PDF-1.2"
    assert sleeps == [1.0]


def test_session_fetch_pdf_rejects_non_pdf():
    """Test session fetch pdf rejects non pdf."""
    http = FakeHttp(
        post_responses=[token_response()],
        get_responses=[FakeResponse(content=b"<html>not a pdf</html>")],
    )
    session = make_session(http)

    assert session.fetch_pdf("US12776232B2") is None


def test_session_get_pdf_url():
    """Test session get pdf url."""
    http = FakeHttp(post_responses=[token_response()])
    session = make_session(http)
    assert session.get_pdf_url("US12776232B2") == (
        "https://ppubs.uspto.gov/api/pdf/downloadPdf/US-12776232-B2"
        "?source=USPAT&requestToken=token-1"
    )


def test_session_token_requires_header():
    """Test a session response without an access token is rejected."""
    http = FakeHttp(post_responses=[FakeResponse()])
    session = make_session(http)
    with pytest.raises(PpubsSessionError, match="x-access-token"):
        session.get_token()


def test_session_returns_none_for_unknown_document():
    """Test unknown documents yield no PDF URL or content."""
    session = make_session(FakeHttp())
    assert session.get_pdf_url("EP666666") is None
    assert session.fetch_pdf("EP666666") is None


def test_session_fetch_pdf_gives_up_after_unauthorized():
    """Test repeated authorization failures stop the download."""
    http = FakeHttp(
        post_responses=[token_response("token-1"), token_response("token-2")],
        get_responses=[FakeResponse(status_code=401), FakeResponse(status_code=401)],
    )
    session = make_session(http)
    assert session.fetch_pdf("US12776232B2") is None


def test_session_fetch_pdf_returns_none_for_unexpected_status():
    """Test unexpected upstream statuses yield no document."""
    http = FakeHttp(
        post_responses=[token_response()],
        get_responses=[FakeResponse(status_code=500)],
    )
    session = make_session(http)
    assert session.fetch_pdf("US12776232B2") is None


def test_session_fetch_pdf_raises_when_rate_limited():
    """Test exhausted rate-limit retries raise a dedicated error."""
    http = FakeHttp(
        post_responses=[token_response()],
        get_responses=[FakeResponse(status_code=429) for _ in range(3)],
    )
    sleeps = []
    session = make_session(http, sleep=sleeps.append)

    with pytest.raises(PpubsRateLimitError, match="rate limit exceeded"):
        session.fetch_pdf("US12776232B2")
    assert sleeps == [5.0, 5.0, 5.0]


def test_retry_after_parsing():
    """Test Retry-After headers are parsed with safe defaults."""
    def response_with(**headers):
        """Build a requests response with the given headers."""
        response = requests.Response()
        response.headers.update(headers)
        return response

    assert PpubsSession._retry_after(response_with()) == 5.0
    assert PpubsSession._retry_after(response_with(**{"Retry-After": "2"})) == 2.0
    assert PpubsSession._retry_after(response_with(**{"Retry-After": "0"})) == 1.0
    assert PpubsSession._retry_after(response_with(**{"Retry-After": "soon"})) == 5.0


def test_throttle_waits_for_request_interval():
    """Test consecutive requests honour the configured interval."""
    times = iter([1000.4, 1000.4])
    sleeps = []
    session = make_session(
        FakeHttp(),
        clock=lambda: next(times),
        sleep=sleeps.append,
        request_interval=1.0,
    )
    session._last_request = 1000.0

    session._throttle()

    assert sleeps == pytest.approx([0.6])
    assert session._last_request == 1000.4
