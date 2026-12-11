# -*- coding: utf-8 -*-
import io
import zipfile
from types import SimpleNamespace

import pytest
import requests
from starlette.exceptions import HTTPException

from patzilla.access.generic import pdf


def response(pdf_payload=b"%PDF", datasource="test"):
    return SimpleNamespace(pdf=pdf_payload, datasource=datasource, meta={}, success=False)


def test_pdf_universal_success(monkeypatch):
    monkeypatch.setattr(pdf, "pdf_universal_real", lambda client, patent, response: True)
    result = pdf.pdf_universal("client", "EP666666")
    assert result.success is True


def test_pdf_universal_failure(monkeypatch):
    def broken(client, patent, response):
        raise RuntimeError("boom")

    monkeypatch.setattr(pdf, "pdf_universal_real", broken)
    result = pdf.pdf_universal("client", "EP666666")
    assert result.success is False


def test_pdf_universal_real_invalid_document():
    with pytest.raises(ValueError, match="Unable to decode"):
        pdf.pdf_universal_real(None, "", response())


def test_pdf_universal_real_ep_publication_server(monkeypatch):
    monkeypatch.setattr(pdf, "publicationserver_fetch_pdf", lambda patent: b"%PDF-ep")
    monkeypatch.setattr(pdf, "ops_build_pdf", lambda client, patent: b"%PDF-ops")

    result = response(pdf_payload=None)
    assert pdf.pdf_universal_real("client", "EP666666A1", result) is True
    assert result.pdf == b"%PDF-ep"
    assert result.datasource == "epo-publication-server"


def test_pdf_universal_real_ep_falls_back_to_ops(monkeypatch):
    def missing(patent):
        raise HTTPException(404, "missing")

    monkeypatch.setattr(pdf, "publicationserver_fetch_pdf", missing)
    monkeypatch.setattr(pdf, "ops_build_pdf", lambda client, patent: b"%PDF-ops")

    result = response(pdf_payload=None)
    pdf.pdf_universal_real("client", "EP666666A1", result)
    assert result.pdf == b"%PDF-ops"
    assert result.datasource == "epo-ops"


def test_pdf_universal_real_ep_logs_unexpected_error(monkeypatch):
    def broken(patent):
        raise RuntimeError("unexpected")

    monkeypatch.setattr(pdf, "publicationserver_fetch_pdf", broken)
    monkeypatch.setattr(pdf, "exception_traceback", lambda: "traceback")
    monkeypatch.setattr(pdf, "ops_build_pdf", lambda client, patent: b"%PDF-ops")

    result = response(pdf_payload=None)
    pdf.pdf_universal_real("client", "EP666666A1", result)
    assert result.pdf == b"%PDF-ops"


def test_pdf_universal_real_us(monkeypatch):
    monkeypatch.setattr(pdf, "uspto_fetch_pdf", lambda patent: b"%PDF-us")
    result = response(pdf_payload=None)
    pdf.pdf_universal_real("client", "US9317610", result)
    assert result.pdf == b"%PDF-us"
    assert result.datasource == "uspto"


def test_pdf_universal_real_us_unexpected_error(monkeypatch):
    def broken(patent):
        raise RuntimeError("unexpected")

    monkeypatch.setattr(pdf, "uspto_fetch_pdf", broken)
    monkeypatch.setattr(pdf, "exception_traceback", lambda: "traceback")
    monkeypatch.setattr(pdf, "ops_build_pdf", lambda client, patent: b"%PDF-ops")

    result = response(pdf_payload=None)
    pdf.pdf_universal_real("client", "US9317610", result)
    assert result.pdf == b"%PDF-ops"


def test_pdf_universal_real_us_timeout_falls_back_to_ops(monkeypatch):
    """Test a USPTO timeout still allows EPO OPS to provide the document."""
    def timeout(patent):
        raise requests.Timeout("connection timed out")

    monkeypatch.setattr(pdf, "uspto_fetch_pdf", timeout)
    monkeypatch.setattr(pdf, "exception_traceback", lambda: "traceback")
    monkeypatch.setattr(pdf, "ops_build_pdf", lambda client, patent: b"%PDF-ops")

    result = response(pdf_payload=None)
    assert pdf.pdf_universal_real("client", "US2548918", result) is True
    assert result.pdf == b"%PDF-ops"
    assert result.datasource == "epo-ops"


def test_pdf_universal_real_ops_error_is_swallowed(monkeypatch):
    def broken(client, patent):
        raise HTTPException(404, "missing")

    monkeypatch.setattr(pdf, "ops_build_pdf", broken)
    result = response(pdf_payload=None)
    assert pdf.pdf_universal_real("client", "DE19630877", result) is True
    assert result.pdf is None


def test_pdf_universal_real_ops_unexpected_error(monkeypatch):
    def broken(client, patent):
        raise RuntimeError("unexpected")

    monkeypatch.setattr(pdf, "ops_build_pdf", broken)
    monkeypatch.setattr(pdf, "exception_traceback", lambda: "traceback")
    result = response(pdf_payload=None)
    assert pdf.pdf_universal_real("client", "DE19630877", result) is True
    assert result.pdf is None


def test_pdf_universal_real_without_client():
    result = response(pdf_payload=None)
    assert pdf.pdf_universal_real(None, "DE19630877", result) is True
    assert result.pdf is None


def test_pdf_ziparchive(monkeypatch):
    def universal(client, patent):
        if patent == "EP1":
            return SimpleNamespace(pdf=b"%PDF-1")
        if patent == "EP2":
            return SimpleNamespace(pdf=None)
        if patent == "EP3":
            raise HTTPException(404, "missing")
        raise AssertionError("unexpected patent")

    monkeypatch.setattr(pdf, "pdf_universal", universal)

    payload = pdf.pdf_ziparchive(None, [None, "", "EP1", "EP2", "EP3"])["zip"]
    archive = zipfile.ZipFile(io.BytesIO(payload))
    assert archive.read("/EP1.pdf") == b"%PDF-1"
    report = archive.read("/@report.txt").decode()
    assert "Delivered files (1)" in report
    assert "EP1" in report
    assert "Missing files (2)" in report
    assert "EP2" in report
    assert "EP3" in report


def test_pdf_ziparchive_raises_unexpected_error(monkeypatch):
    def universal(client, patent):
        raise RuntimeError("unexpected")

    monkeypatch.setattr(pdf, "pdf_universal", universal)

    with pytest.raises(RuntimeError, match="unexpected"):
        pdf.pdf_ziparchive(None, ["EP1"])


def test_pdf_ziparchive_with_custom_path(monkeypatch):
    monkeypatch.setattr(pdf, "pdf_universal", lambda client, patent: SimpleNamespace(pdf=b"%PDF"))

    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        pdf.pdf_ziparchive_add(None, archive, ["EP1"], path="collection")

    archive = zipfile.ZipFile(io.BytesIO(buffer.getvalue()))
    assert archive.read("collection/EP1.pdf") == b"%PDF"
    assert "collection/@report.txt" in archive.namelist()
