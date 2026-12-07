from io import BytesIO
from zipfile import ZipFile

import pytest
from munch import munchify
from openpyxl import load_workbook

from patzilla.navigator.dossier.xlsx import ExcelDossier
from patzilla.navigator.dossier.base import Dossier


def test_xlsx_contains_queries_and_comments(dossier_data, tmp_path, monkeypatch):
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


def test_zip_contains_xlsx_report(dossier_data, monkeypatch):

    options = munchify({
        "report": {"xlsx": True, "pdf": False, "csv": False, "json": False},
        "media": {
            "pdf": False, "biblio": False, "description": False,
            "claims": False, "register": False, "family": False,
        },
    })

    with ZipFile(BytesIO(Dossier(dossier_data).to_zip(options=options))) as archive:
        xlsx_payload = archive.read("report/@dossier.xlsx")
        assert xlsx_payload.startswith(b"PK\x03\x04\x14")
