# -*- coding: utf-8 -*-
import xmlrpc.client

import pytest
import requests

from patzilla.util.network.requests_xmlrpclib import RequestsTransport


class FakeResponse:
    def __init__(self, text="", status_code=200, headers=None):
        self.text = text
        self.status_code = status_code
        self.headers = headers or {}

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError("upstream failed")


class FakeClient:
    def __init__(self, response):
        self.response = response
        self.calls = []

    def post(self, url, data=None, headers=None, timeout=None):
        self.calls.append({"url": url, "data": data, "headers": headers, "timeout": timeout})
        return self.response


def xmlrpc_response(value):
    return xmlrpc.client.dumps((value,), methodresponse=True)


def test_transport_initialization_options():
    session = FakeClient(FakeResponse())
    transport = RequestsTransport(session=session, timeout=12)
    assert transport.session is session
    assert transport.timeout == 12

    plain = RequestsTransport()
    assert plain.session is None
    assert plain.timeout is None

    assert plain._build_url("example.org", "RPC2") == "http://example.org/RPC2"
    plain.use_https = True
    assert plain._build_url("example.org", "RPC2") == "https://example.org/RPC2"


def test_request_success(monkeypatch):
    response = FakeResponse(text=xmlrpc_response({"status": "ok"}))
    client = FakeClient(response)
    transport = RequestsTransport(session=client, timeout=5)

    result = transport.request("example.org", "RPC2", "<request/>", verbose=False)

    assert result == ({"status": "ok"},)
    assert len(client.calls) == 1
    assert client.calls[0] == {
        "url": "http://example.org/RPC2",
        "data": "<request/>",
        "headers": {
            "User-Agent": RequestsTransport.user_agent,
            "Content-Type": "text/xml",
        },
        "timeout": 5,
    }


def test_request_uses_requests_module_by_default(monkeypatch):
    calls = []

    def fake_post(url, data=None, headers=None, timeout=None):
        calls.append((url, data, headers, timeout))
        return FakeResponse(text=xmlrpc_response(42))

    monkeypatch.setattr(requests, "post", fake_post)
    transport = RequestsTransport()
    assert transport.request("example.org", "RPC2", "<request/>", verbose=False) == (42,)
    assert calls[0][0] == "http://example.org/RPC2"


def test_request_propagates_value_errors():
    class BrokenClient:
        def post(self, *args, **kwargs):
            raise ValueError("invalid request")

    transport = RequestsTransport(session=BrokenClient())
    with pytest.raises(ValueError, match="invalid request"):
        transport.request("example.org", "RPC2", "<request/>", verbose=False)


def test_request_propagates_other_exceptions():
    class BrokenClient:
        def post(self, *args, **kwargs):
            raise RuntimeError("connection reset")

    transport = RequestsTransport(session=BrokenClient())
    with pytest.raises(RuntimeError, match="connection reset"):
        transport.request("example.org", "RPC2", "<request/>", verbose=False)


def test_request_converts_http_errors_to_protocol_errors():
    response = FakeResponse(status_code=503, headers={"X-Reason": "unavailable"})
    transport = RequestsTransport(session=FakeClient(response))

    with pytest.raises(xmlrpc.client.ProtocolError) as exc_info:
        transport.request("example.org", "RPC2", "<request/>", verbose=False)

    error = exc_info.value
    assert error.url == "http://example.org/RPC2"
    assert error.errcode == 503
    assert error.errmsg == "upstream failed"
    assert error.headers == {"X-Reason": "unavailable"}


def test_parse_response_uses_xmlrpc_parser():
    transport = RequestsTransport()
    response = FakeResponse(text=xmlrpc_response(["a", "b"]))
    assert transport.parse_response(response) == (["a", "b"],)
