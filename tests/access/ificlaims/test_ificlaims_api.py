# -*- coding: utf-8 -*-
import json
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from patzilla.access.ificlaims import api
from patzilla.access.ificlaims.client import IFIClaimsException


def make_response(payload=b"payload", number="EP666666A1"):
    return SimpleNamespace(
        payload=payload,
        ucid="EP-0666666-A1",
        ucid_natural=number,
    )


def test_document_identifier():
    identifier = api.IFIClaimsDocumentIdentifier("EP666666A1")
    assert identifier.format_ucid() == "EP-0666666-A1"
    assert identifier.format_ucid_natural() == "EP0666666A1"

    identifier = api.IFIClaimsDocumentIdentifier("US9317610")
    assert identifier.format_ucid() == "US-9317610-"
    assert identifier.format_ucid_natural() == "US9317610"


def test_document_response_disposition():
    response = api.IFIClaimsDocumentResponse()
    assert response.disposition_inline is False

    for mimetype in response.inline_mimetypes:
        response.mimetype = mimetype
        assert response.disposition_inline is True

    response.mimetype = "application/zip"
    assert response.disposition_inline is False


@pytest.mark.parametrize(
    "format,mimetype,suffix,seq,expected_filename",
    [
        ("xml", "text/xml", "xml", None, "EP0666666A1.xml"),
        ("json", "application/json", "json", None, "EP0666666A1.json"),
        ("pdf", "application/pdf", "pdf", None, "EP0666666A1.pdf"),
        ("tif", "image/tiff", "tif", 1, "EP0666666A1-1.tif"),
        ("png", "image/png", "png", 1, "EP0666666A1-1.png"),
        ("bin", "application/octet-stream", "bin", None, "EP0666666A1.bin"),
    ],
)
def test_document_request_download(monkeypatch, format, mimetype, suffix, seq, expected_filename):
    fetch = Mock(return_value=b"content")
    monkeypatch.setattr(api, "ificlaims_fetch", fetch)

    request = api.IFIClaimsDocumentRequest(None, "EP666666A1", format)
    result = request.download()

    assert result is request
    assert request.response.payload == b"content"
    assert request.response.mimetype == mimetype
    assert request.response.filename == expected_filename
    fetch.assert_called_once_with(None, "EP-0666666-A1", format, request.options)
    if seq is not None:
        assert request.options["seq"] == seq


def test_document_request_tif_with_sequence(monkeypatch):
    monkeypatch.setattr(api, "ificlaims_fetch", Mock(return_value=b"content"))
    request = api.IFIClaimsDocumentRequest(None, "EP666666A1", "tif", options={"seq": 3})
    request.download()
    assert request.response.filename == "EP0666666A1-3.tif"


def test_document_request_transform():
    request = api.IFIClaimsDocumentRequest(None, "EP666666A1", "xml")
    assert request.transform() is request

    request.response.payload = "<root/>"
    request.options["pretty"] = True
    request.format = "xml"
    request.response.json = Mock()
    from patzilla.access.ificlaims import api as api_module

    original = api_module.pretty_print
    try:
        api_module.pretty_print = lambda payload: "<pretty/>"
        assert request.transform().response.payload == "<pretty/>"
    finally:
        api_module.pretty_print = original

    request.response.payload = '{"a":1}'
    request.format = "json"
    assert json.loads(request.transform().response.payload) == {"a": 1}


def test_ificlaims_download(monkeypatch):
    response = make_response()
    instance = Mock()
    instance.response = response
    instance.download.return_value = instance
    instance.transform.return_value = instance
    factory = Mock(return_value=instance)
    monkeypatch.setattr(api, "IFIClaimsDocumentRequest", factory)

    result = api.ificlaims_download(None, "EP666666A1", "xml", options={"pretty": True})
    assert result is response
    instance.download.assert_called_once_with()
    instance.transform.assert_called_once_with()
    assert factory.call_args.args == (None, "EP666666A1", "xml")


def test_download_single(monkeypatch):
    response = make_response()

    monkeypatch.setattr(api, "ificlaims_download", Mock(return_value=response))
    assert api.ificlaims_download_single(None, "EP1", "xml") is response

    monkeypatch.setattr(api, "ificlaims_download", Mock(return_value=make_response(payload=None)))
    assert api.ificlaims_download_single(None, "EP2", "xml") is None

    def failing(*args, **kwargs):
        raise IFIClaimsException("missing")

    monkeypatch.setattr(api, "ificlaims_download", failing)
    assert api.ificlaims_download_single(None, "EP3", "xml") is None


def test_download_multi(monkeypatch):
    def single(client, number, format, options=None):
        if number in ["N4", "N7"]:
            raise RuntimeError("broken")
        if number == "N5":
            return None
        return make_response(number=number)

    monkeypatch.setattr(api, "ificlaims_download_single", single)

    numbers = ["N1", "N2", "N4", "N5", "N7"]
    result = api.ificlaims_download_multi(None, numbers, ["xml:pretty"])

    assert result["report"]["N1"]["format"]["xml"] is True
    assert result["report"]["N2"]["format"]["xml"] is True
    assert result["report"]["N4"]["format"]["xml"] is False
    assert result["report"]["N5"]["format"]["xml"] is False
    assert result["report"]["N7"]["format"]["xml"] is False
    assert len(result["results"]) == 2


def test_download_multi_drawings(monkeypatch):
    def single(client, number, format, options=None):
        if number == "N3":
            if options.get("seq", 1) <= 2:
                return make_response(number=number)
            return None
        if number == "N6":
            if options.get("seq", 1) == 1:
                return make_response(number=number)
            raise RuntimeError("broken next")
        raise AssertionError("unexpected number")

    monkeypatch.setattr(api, "ificlaims_download_single", single)

    result = api.ificlaims_download_multi(None, ["N3", "N6"], ["tif:pretty"])

    assert result["report"]["N3"]["format"]["tif"] is True
    assert result["report"]["N3"]["count"]["tif"] == 2
    assert result["report"]["N6"]["format"]["tif"] is True
    assert result["report"]["N6"]["count"]["tif"] == 1
    assert len(result["results"]) == 3
