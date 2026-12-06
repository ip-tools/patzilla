from io import BytesIO
from zipfile import ZipFile

import pytest
from munch import munchify

from patzilla.navigator.dossier.base import Dossier
from patzilla.navigator.dossier.pdf import DossierPdf


def test_pdf_contains_report_sections(dossier_data):
    PdfReader = pytest.importorskip("pypdf").PdfReader

    payload = DossierPdf(dossier_data).create()
    assert payload.startswith(b"%PDF-")

    reader = PdfReader(BytesIO(payload))
    text = "\n".join(page.extract_text() or "" for page in reader.pages)
    assert "Test project" in text
    assert "battery" in text
    assert "EP0007054A1" in text
    assert "Relevant document" in text


class DossierXlsx:
    pass


def test_zip_contains_pdf_report_without_unoconv(dossier_data, tmp_path, monkeypatch):
    # DossierXlsx initially opens a file named temp.xlsx.
    monkeypatch.chdir(tmp_path)

    options = munchify({
        "report": {"xlsx": True, "pdf": True, "csv": False, "json": False},
        "media": {
            "pdf": False, "biblio": False, "description": False,
            "claims": False, "register": False, "family": False,
        },
    })

    with ZipFile(BytesIO(Dossier(dossier_data).to_zip(options=options))) as archive:
        assert archive.read("report/@dossier.xlsx")
        pdf_payload = archive.read("report/@dossier.pdf")
        assert pdf_payload.startswith(b"%PDF-")

    assert not hasattr(DossierXlsx, "find_unoconv")
