# -*- coding: utf-8 -*-
import json
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
import requests
from munch import Munch

from patzilla.access.generic.exceptions import NoResultsException, SearchException
from patzilla.access.ificlaims import client as ifi_client
from patzilla.access.ificlaims.client import (
    IFIClaimsClient,
    IFIClaimsFormatException,
    IFIClaimsSearchResponse,
    LoginException,
    ificlaims_crawl,
    ificlaims_fetch,
    ificlaims_search,
)
from patzilla.util.data.container import SmartMunch


class FakeResponse:
    def __init__(self, status_code=200, json_data=None, text="", content_type="application/json", reason="OK"):
        self.status_code = status_code
        self._json = json_data
        self.text = text
        self.headers = {"Content-Type": content_type}
        self.reason = reason
        self.content = b""

    def json(self):
        return self._json

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError("status {}".format(self.status_code))


def search_payload(total=1):
    return {
        "status": "success",
        "time": 1.5,
        "content": {
            "responseHeader": {
                "params": {"start": "0", "rows": "250"},
                "pager": {"totalEntries": total, "entriesOnThisPage": 1},
            },
            "response": {"docs": [{"ucid": "EP-0666666-A1", "fam": "123"}]},
        },
    }


def make_client(uri_json="https://ifi-json.example"):
    return IFIClaimsClient("https://ifi.example", uri_json=uri_json, username="user", password="secret")


def test_login_logout_and_headers():
    client = make_client()
    assert client.token is None
    assert client.login() is True
    assert client.token is True
    client.logout()
    assert client.stale is True
    assert client.get_authentication_headers() == {"X-User": "user", "X-Password": "secret"}


def test_search_method(monkeypatch):
    client = make_client()
    monkeypatch.setattr(ifi_client, "ificlaims_search", lambda c, q, o: "result")
    assert client.search_method(Munch(expression="q"), {}) == "result"


def test_search_real_success(monkeypatch):
    get = Mock(return_value=FakeResponse(json_data=search_payload()))
    monkeypatch.setattr(ifi_client.requests, "get", get)
    client = make_client()

    result = client.search_real(Munch(expression="pn:EP666666"))

    assert result["numbers"] == ["EP0666666A1"]
    assert result.meta.navigator.count_total == 1
    assert result.meta.navigator.count_page == 1
    assert result.meta.upstream.name == "ifi"
    assert result.meta.upstream.params.start == "0"
    assert client.token is True
    get.assert_called_once()
    assert get.call_args.args[0] == "https://ifi.example/search/query"


@pytest.mark.parametrize(
    "error,expected",
    [
        (
            {"code": 500, "msg": "maxClauseCount is set to 1024"},
            "Too many terms",
        ),
        (
            {"code": 503, "msg": "no servers hosting shard"},
            "Database might be offline",
        ),
        (
            {"code": 500, "trace": "stacktrace"},
            "Unknown exception",
        ),
        (
            {"code": 400, "msg": "ParseException: Encountered problem at line 1."},
            "SyntaxError",
        ),
        (
            {"code": 400, "msg": "regular error"},
            "regular error",
        ),
    ],
)
def test_search_real_upstream_errors(monkeypatch, error, expected):
    payload = {"status": "success", "content": {"error": error}}
    monkeypatch.setattr(
        ifi_client.requests,
        "get",
        Mock(return_value=FakeResponse(json_data=payload)),
    )

    with pytest.raises(SearchException) as exc_info:
        make_client().search_real(Munch(expression="q"))
    assert expected in (exc_info.value.user_info + str(exc_info.value))


def test_search_real_status_error(monkeypatch):
    payload = {"status": "error", "message": "JSON error: failed to read response object"}
    monkeypatch.setattr(
        ifi_client.requests,
        "get",
        Mock(return_value=FakeResponse(json_data=payload)),
    )
    with pytest.raises(SearchException) as exc_info:
        make_client().search_real(Munch(expression="q"))
    assert "Database might be offline" in exc_info.value.user_info


def test_search_real_unknown_status(monkeypatch):
    monkeypatch.setattr(
        ifi_client.requests,
        "get",
        Mock(return_value=FakeResponse(json_data={"status": "unknown"})),
    )
    with pytest.raises(SearchException, match="could not be parsed"):
        make_client().search_real(Munch(expression="q"))


def test_search_real_http_error(monkeypatch):
    response = FakeResponse(
        status_code=500,
        text="<html><body>Error<br/>Details</body></html>",
        content_type="text/html",
        reason="Server Error",
    )
    monkeypatch.setattr(ifi_client.requests, "get", Mock(return_value=response))
    client = make_client()

    with pytest.raises(SearchException) as exc_info:
        client.search_real(Munch(expression="q"))

    assert client.stale is True
    assert "Error" in str(exc_info.value)
    assert "\r\n" not in str(exc_info.value)


def test_search_real_http_error_plain_text(monkeypatch):
    response = FakeResponse(status_code=503, text="offline", content_type="text/plain")
    monkeypatch.setattr(ifi_client.requests, "get", Mock(return_value=response))

    with pytest.raises(SearchException):
        make_client().search_real(Munch(expression="q"))


def test_search_real_request_exception(monkeypatch):
    error = requests.RequestException("offline")
    setattr(error, "message", "offline")
    monkeypatch.setattr(
        ifi_client.requests,
        "get",
        Mock(side_effect=error),
    )
    client = make_client()

    with pytest.raises(SearchException):
        client.search_real(Munch(expression="q"))
    assert client.stale is True


def test_text_fetch_requires_json_uri():
    client = make_client(uri_json=None)
    with pytest.raises(ValueError, match="JSON URI not defined"):
        client.text_fetch.__wrapped__(client, "EP-0666666-A1", "xml")


def test_text_fetch_unknown_format():
    client = make_client()
    with pytest.raises(ValueError, match="Unknown format"):
        client.text_fetch.__wrapped__(client, "EP-0666666-A1", "pdf")


@pytest.mark.parametrize("format,mimetype", [("xml", "text/xml"), ("json", "application/json")])
def test_text_fetch_success(monkeypatch, format, mimetype):
    response = FakeResponse(text="payload", content_type=mimetype)
    get = Mock(return_value=response)
    monkeypatch.setattr(ifi_client.requests, "get", get)
    client = make_client()

    assert client.text_fetch.__wrapped__(client, "EP-1", format) == "payload"
    get.assert_called_once()
    assert get.call_args.kwargs["params"] == {"ucid": "EP-1"}
    assert get.call_args.kwargs["headers"]["Accept"] == mimetype


def test_text_fetch_wrong_content_type(monkeypatch):
    response = FakeResponse(status_code=200, text="payload", content_type="text/html")
    monkeypatch.setattr(ifi_client.requests, "get", Mock(return_value=response))
    client = make_client()

    with pytest.raises(ValueError, match="wrong data format"):
        client.text_fetch.__wrapped__(client, "EP-2", "xml")


def test_attachment_list(monkeypatch):
    get = Mock(return_value=FakeResponse(json_data={"attachments": []}))
    monkeypatch.setattr(ifi_client.requests, "get", get)
    client = make_client()

    assert client.attachment_list.__wrapped__(client, "EP-1") == {"attachments": []}
    assert get.call_args.args[0] == "https://ifi.example/attachment/list"

    monkeypatch.setattr(ifi_client.requests, "get", Mock(return_value=FakeResponse(status_code=500, text="error")))
    assert client.attachment_list.__wrapped__(client, "EP-2") is None


def test_attachment_fetch(monkeypatch):
    get = Mock(return_value=FakeResponse(status_code=200))
    monkeypatch.setattr(ifi_client.requests, "get", get)
    client = make_client()

    response = FakeResponse(status_code=200)
    response.content = b"attachment"
    get.return_value = response
    assert client.attachment_fetch.__wrapped__(client, "/path/1") == b"attachment"
    assert get.call_args.args[0] == "https://ifi.example/attachment/fetch"

    get.return_value = FakeResponse(status_code=404, text="missing")
    assert client.attachment_fetch.__wrapped__(client, "/path/2") is None


def test_pdf_fetch(monkeypatch):
    client = make_client()
    monkeypatch.setattr(client, "attachment_list", lambda ucid: None)
    assert client.pdf_fetch("EP-1") is None

    monkeypatch.setattr(client, "attachment_list", lambda ucid: {"attachments": []})
    assert client.pdf_fetch("EP-2") is None

    monkeypatch.setattr(
        client,
        "attachment_list",
        lambda ucid: {"attachments": [{"media": "image/tiff", "path": "/tif"}]},
    )
    assert client.pdf_fetch("EP-3") is None

    monkeypatch.setattr(
        client,
        "attachment_list",
        lambda ucid: {"attachments": [{"media": "application/pdf", "path": "/pdf"}]},
    )
    monkeypatch.setattr(client, "attachment_fetch", lambda path: b"pdf")
    assert client.pdf_fetch("EP-4") == b"pdf"


def test_tif_attachments(monkeypatch):
    client = make_client()
    monkeypatch.setattr(client, "attachment_list", lambda ucid: None)
    assert client.tif_attachments("EP-1") is None

    monkeypatch.setattr(client, "attachment_list", lambda ucid: {"attachments": []})
    assert client.tif_attachments("EP-2") is None

    attachments = [
        {"media": "application/pdf", "path": "/pdf"},
        {"media": "image/tiff", "path": "/tif"},
        {"media": "image/jpeg", "path": "/jpeg"},
    ]
    monkeypatch.setattr(client, "attachment_list", lambda ucid: {"attachments": attachments})
    assert client.tif_attachments("EP-3") == attachments[1:]


def test_tif_fetch(monkeypatch):
    client = make_client()
    monkeypatch.setattr(client, "tif_attachments", lambda ucid: None)
    assert client.tif_fetch("EP-1") is None

    monkeypatch.setattr(client, "tif_attachments", lambda ucid: [])
    assert client.tif_fetch("EP-2") is None

    attachments = [{"path": "/tif1"}, {"path": "/tif2"}]
    monkeypatch.setattr(client, "tif_attachments", lambda ucid: attachments)
    monkeypatch.setattr(client, "attachment_fetch", lambda path: path.encode())
    assert client.tif_fetch("EP-3", seq=2) == b"/tif2"
    assert client.tif_fetch("EP-3", seq=3) is None


def test_png_fetch(monkeypatch):
    client = make_client()
    monkeypatch.setattr(client, "tif_fetch", lambda ucid, seq=1: None)
    assert client.png_fetch.__wrapped__(client, "EP-1") is None

    monkeypatch.setattr(client, "tif_fetch", lambda ucid, seq=1: b"tiff")
    monkeypatch.setattr(ifi_client, "to_png", lambda payload: b"png")
    assert client.png_fetch.__wrapped__(client, "EP-2") == b"png"


def test_login_parse_token():
    client = make_client()
    assert client._login_parse_token('{"token": "abc"}') == "abc"
    with pytest.raises(LoginException):
        client._login_parse_token("{}")


def test_search_response_document_methods():
    response = IFIClaimsSearchResponse(
        search_payload(),
        options=SmartMunch({"offset": 0, "limit": 250}),
    )
    assert response.document_to_number({"ucid": "EP-0666666-A1"}) == "EP0666666A1"
    assert response.document_to_family_id({"fam": "123"}) == "123"


@pytest.mark.parametrize(
    "format,method",
    [
        ("xml", "text_fetch"),
        ("json", "text_fetch"),
        ("pdf", "pdf_fetch"),
        ("tif", "tif_fetch"),
        ("png", "png_fetch"),
    ],
)
def test_ificlaims_fetch(monkeypatch, format, method):
    client = Mock()
    if method in ["text_fetch"]:
        getattr(client, method).return_value = "text"
    else:
        getattr(client, method).return_value = b"payload"

    result = ificlaims_fetch(client, "EP-1", format, options={"seq": 2})
    assert result in ["text", b"payload"]


def test_ificlaims_fetch_unknown_format():
    with pytest.raises(IFIClaimsFormatException, match="Unknown format"):
        ificlaims_fetch(Mock(), "EP-1", "doc")


def test_ificlaims_search(monkeypatch):
    data = SmartMunch.munchify({"meta": {"navigator": {"count_total": 1}}})
    client = Mock()
    client.search.return_value = data
    assert ificlaims_search.__wrapped__(client, Munch(expression="q"), None) is data

    client.search.return_value = SmartMunch.munchify({"meta": {"navigator": {"count_total": 0}}})
    with pytest.raises(NoResultsException):
        ificlaims_search.__wrapped__(client, Munch(expression="q2"), None)

    client.search.side_effect = SearchException("failed")
    with pytest.raises(SearchException):
        ificlaims_search.__wrapped__(client, Munch(expression="q3"), None)
    assert client.stale is True


def test_ificlaims_crawl():
    client = Mock()
    client.crawl.return_value = "crawl-result"
    assert ificlaims_crawl.__wrapped__(client, "biblio", Munch(expression="q"), 10, options={}) == "crawl-result"

    client.crawl.side_effect = SyntaxError("bad")
    with pytest.raises(SyntaxError):
        ificlaims_crawl.__wrapped__(client, "biblio", Munch(expression="q2"), 10, options={})
