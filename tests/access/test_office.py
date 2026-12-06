# -*- coding: utf-8 -*-
import pytest
from fastapi import HTTPException
from fastapi.responses import PlainTextResponse, RedirectResponse

from patzilla.access.office import jump_office


def test_empty_document_number():
    with pytest.raises(HTTPException) as exc_info:
        jump_office("dpma", "register", "patent", "")
    assert exc_info.value.status_code == 404


def test_dpma_register(monkeypatch):
    from patzilla.access.dpma.dpmaregister import DpmaRegisterAccess

    monkeypatch.setattr(
        DpmaRegisterAccess, "get_document_url", lambda self, number: "https://register.example/{}".format(number)
    )

    response = jump_office("dpma", "register", "patent", "EP666666")
    assert isinstance(response, PlainTextResponse)
    assert response.body == b"https://register.example/EP666666"

    response = jump_office("dpma", "register", "patent", "EP666666", redirect="true")
    assert isinstance(response, RedirectResponse)
    assert response.headers["location"] == "https://register.example/EP666666"


def test_dpma_register_failure(monkeypatch):
    from patzilla.access.dpma.dpmaregister import DpmaRegisterAccess

    def fail(self, number):
        raise RuntimeError("not found upstream")

    monkeypatch.setattr(DpmaRegisterAccess, "get_document_url", fail)

    with pytest.raises(HTTPException) as exc_info:
        jump_office("dpma", "register", "patent", "EP000000")
    assert exc_info.value.status_code == 404
    assert "EP000000" in exc_info.value.detail


@pytest.mark.parametrize(
    "service,document_type,number,expected",
    [
        ("biblio", "publication", "US9317610", "https://patft.uspto.gov/netacgi/nph-Parser"),
        ("biblio", "application", "US20160105912", "https://appft.uspto.gov/netacgi/nph-Parser"),
        ("images", "publication", "US9317610", "https://pdfpiw.uspto.gov/.piw?docid=9317610"),
        ("images", "application", "US20160105912", "https://pdfaiw.uspto.gov/.aiw?docid=20160105912"),
    ],
)
def test_uspto_links(service, document_type, number, expected):
    response = jump_office("uspto", service, document_type, number)
    assert isinstance(response, PlainTextResponse)
    assert response.body.decode().startswith(expected)


def test_uspto_global_dossier():
    response = jump_office("uspto", "global-dossier", "publication", "DE19630877")
    assert response.body == b"https://globaldossier.uspto.gov/#/result/publication/DE/19630877/1"


def test_google_patents():
    response = jump_office("google", "patents", "publication", "EP666666B1")
    assert response.body == b"https://patents.google.com/patent/EP0666666B1"

    redirect = jump_office("google", "patents", "publication", "EP666666B1", redirect="yes")
    assert isinstance(redirect, RedirectResponse)
    assert redirect.status_code == 302


@pytest.mark.parametrize(
    "office,service,document_type,number",
    [
        ("unknown", "register", "patent", "EP666666"),
        ("uspto", "biblio", "unknown", "US9317610"),
        ("uspto", "images", "unknown", "US9317610"),
        ("google", "unknown", "publication", "EP666666B1"),
    ],
)
def test_unresolvable_documents(office, service, document_type, number):
    with pytest.raises(HTTPException) as exc_info:
        jump_office(office, service, document_type, number)
    assert exc_info.value.status_code == 404
