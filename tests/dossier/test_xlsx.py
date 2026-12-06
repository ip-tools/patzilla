from io import BytesIO
from zipfile import ZipFile

import pytest
from munch import munchify
from openpyxl import load_workbook

from patzilla.navigator.dossier.xlsx import ExcelDossier
from patzilla.navigator.dossier.base import Dossier


def test_xlsx_contains_queries_and_comments(dossier_data, tmp_path, monkeypatch):
    # DossierXlsx initially opens a file named temp.xlsx.
    monkeypatch.chdir(tmp_path)
    payload = ExcelDossier(dossier_data).create()

    workbook = load_workbook(BytesIO(payload), data_only=True)
    try:
        assert set(workbook.sheetnames) == {
            "cover", "queries", "rated", "dismissed", "seen", "comments",
        }
        assert workbook["queries"]["B2"].value == "battery"
        assert workbook["comments"]["B2"].value == "Relevant document"
    finally:
        workbook.close()


@pytest.mark.parametrize("conversion_fails", [False, True])
def test_zip_handles_pdf_conversion(dossier_data, monkeypatch, conversion_fails):
    class StubXlsx:
        def __init__(self, data):
            pass

        def create(self):
            return b"workbook"

        def to_pdf(self, payload=None):
            assert payload == b"workbook"
            if conversion_fails:
                raise RuntimeError("conversion failed")
            return b"pdf"

    from patzilla.navigator.dossier import xlsx as xlsx_module
    monkeypatch.setattr(xlsx_module, "ExcelDossier", StubXlsx)

    options = munchify({
        "report": {"xlsx": True, "pdf": True, "csv": False, "json": False},
        "media": {
            "pdf": False, "biblio": False, "description": False,
            "claims": False, "register": False, "family": False,
        },
    })

    payload = Dossier(dossier_data).to_zip(options=options)

    with ZipFile(BytesIO(payload)) as archive:
        assert archive.read("report/@dossier.xlsx") == b"workbook"
        if conversion_fails:
            assert "report/@dossier.pdf" not in archive.namelist()
            report = archive.read("report/@report.txt").decode("utf-8")
            assert report == "Failed report artifacts (1):\npdf"
        else:
            assert archive.read("report/@dossier.pdf") == b"pdf"
            assert "report/@report.txt" not in archive.namelist()
