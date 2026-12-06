# -*- coding: utf-8 -*-
import pytest
from fastapi import HTTPException

from patzilla.navigator.services import espacenet


def test_abstract_handler(monkeypatch):
    monkeypatch.setattr(espacenet, "espacenet_abstract", lambda patent: {"xml": patent})
    assert espacenet.espacenet_abstract_handler("EP666666") == {"xml": "EP666666"}

    monkeypatch.setattr(espacenet, "espacenet_abstract", MockRaise(KeyError("missing")))
    with pytest.raises(HTTPException) as exc_info:
        espacenet.espacenet_abstract_handler("EP666666")
    assert exc_info.value.status_code == 404

    monkeypatch.setattr(espacenet, "espacenet_abstract", MockRaise(ValueError("failure")))
    with pytest.raises(HTTPException) as exc_info:
        espacenet.espacenet_abstract_handler("EP666666")
    assert exc_info.value.status_code == 400


def test_claims_handler(monkeypatch):
    monkeypatch.setattr(espacenet, "espacenet_claims", lambda patent: {"xml": patent})
    assert espacenet.espacenet_claims_handler("EP666666") == {"xml": "EP666666"}

    monkeypatch.setattr(espacenet, "espacenet_claims", MockRaise(KeyError("missing")))
    with pytest.raises(HTTPException) as exc_info:
        espacenet.espacenet_claims_handler("EP666666")
    assert exc_info.value.status_code == 404

    monkeypatch.setattr(espacenet, "espacenet_claims", MockRaise(ValueError("failure")))
    with pytest.raises(HTTPException) as exc_info:
        espacenet.espacenet_claims_handler("EP666666")
    assert exc_info.value.status_code == 400


def test_description_handler(monkeypatch):
    monkeypatch.setattr(espacenet, "espacenet_description", lambda patent: {"xml": patent})
    assert espacenet.espacenet_description_handler("EP666666") == {"xml": "EP666666"}

    monkeypatch.setattr(espacenet, "espacenet_description", MockRaise(KeyError("missing")))
    with pytest.raises(HTTPException) as exc_info:
        espacenet.espacenet_description_handler("EP666666")
    assert exc_info.value.status_code == 404

    monkeypatch.setattr(espacenet, "espacenet_description", MockRaise(ValueError("failure")))
    with pytest.raises(HTTPException) as exc_info:
        espacenet.espacenet_description_handler("EP666666")
    assert exc_info.value.status_code == 400


class MockRaise:
    def __init__(self, exception):
        self.exception = exception

    def __call__(self, *args, **kwargs):
        raise self.exception
