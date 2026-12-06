# -*- coding: utf-8 -*-
import pytest
from fastapi import HTTPException

from patzilla.access.epo.espacenet import service


def test_status_upstream_espacenet(monkeypatch):
    monkeypatch.setattr(service, "espacenet_claims_handler", lambda patent: {"xml": "claims"})
    assert service.status_upstream_espacenet_handler() == "OK"

    monkeypatch.setattr(service, "espacenet_claims_handler", lambda patent: None)
    with pytest.raises(AssertionError, match="Empty response"):
        service.status_upstream_espacenet_handler()


def test_claims_handler_success(monkeypatch):
    monkeypatch.setattr(service, "espacenet_claims", lambda patent: {"xml": patent})
    assert service.espacenet_claims_handler("EP666666") == {"xml": "EP666666"}


def test_claims_handler_errors(monkeypatch):
    def missing(patent):
        raise KeyError("not found")

    monkeypatch.setattr(service, "espacenet_claims", missing)
    with pytest.raises(HTTPException) as exc_info:
        service.espacenet_claims_handler("EP666666")
    assert exc_info.value.status_code == 404

    def failing(patent):
        raise ValueError("upstream failure")

    monkeypatch.setattr(service, "espacenet_claims", failing)
    with pytest.raises(HTTPException) as exc_info:
        service.espacenet_claims_handler("EP666666")
    assert exc_info.value.status_code == 400


def test_description_handler_success(monkeypatch):
    monkeypatch.setattr(service, "espacenet_description", lambda patent: {"xml": patent})
    assert service.espacenet_description_handler("EP666666") == {"xml": "EP666666"}


def test_description_handler_errors(monkeypatch):
    def missing(patent):
        raise KeyError("not found")

    monkeypatch.setattr(service, "espacenet_description", missing)
    with pytest.raises(HTTPException) as exc_info:
        service.espacenet_description_handler("EP666666")
    assert exc_info.value.status_code == 404

    def failing(patent):
        raise ValueError("upstream failure")

    monkeypatch.setattr(service, "espacenet_description", failing)
    with pytest.raises(HTTPException) as exc_info:
        service.espacenet_description_handler("EP666666")
    assert exc_info.value.status_code == 400
