import csv
import json
from io import BytesIO, StringIO
from types import SimpleNamespace
from unittest.mock import Mock
from zipfile import ZipFile

import pytest
from munch import munchify
from openpyxl import load_workbook
from starlette.exceptions import HTTPException

from patzilla.navigator import export
from patzilla.navigator.export import Dossier, DossierXlsx

from tests.dossier.conftest import dossier_data


def test_metadata_and_csv(dossier_data):
    dossier = Dossier(dossier_data)

    assert dossier.metadata["queries_count"] == 1
    assert dossier.metadata["total_search_count"] == 12
    assert dossier.metadata["total_review_count"] == 1
    assert dossier.metadata["datasource_list"] == "OPS"
    assert "Test project" in dossier.get_summary()

    csv_text = dossier.to_csv(dossier.df_documents).decode("utf-8")
    rows = list(csv.DictReader(StringIO(csv_text)))
    assert rows[0]["document"] == "EP0007054A1"


def test_zip_contains_selected_reports(dossier_data):
    dossier = Dossier(dossier_data)
    options = munchify({
        "report": {"xlsx": False, "pdf": False, "csv": True, "json": True},
        "media": {
            "pdf": False, "biblio": False, "description": False,
            "claims": False, "register": False, "family": False,
        },
    })

    with ZipFile(BytesIO(dossier.to_zip(options=options))) as archive:
        names = set(archive.namelist())
        assert {
            "@metadata.txt",
            "@summary.txt",
            "report/csv/01-queries.csv",
            "report/csv/02-documents.csv",
            "report/csv/03-comments.csv",
            "report/json/01-queries.json",
            "report/json/02-documents.json",
            "report/json/03-comments.json",
        } <= names
        assert "report/@dossier.xlsx" not in names

        queries = json.loads(archive.read("report/json/01-queries.json"))
        assert queries[0]["hits"] == 12
        assert json.loads(queries[0]["criteria"]) == {"title": "battery"}

        documents = json.loads(archive.read("report/json/02-documents.json"))
        assert documents[0]["document"] == "EP0007054A1"


def test_xlsx_contains_queries_and_comments(dossier_data, tmp_path, monkeypatch):
    # DossierXlsx initially opens a file named temp.xlsx.
    monkeypatch.chdir(tmp_path)
    payload = DossierXlsx(dossier_data).create()

    workbook = load_workbook(BytesIO(payload), data_only=True)
    try:
        assert set(workbook.sheetnames) == {
            "cover", "queries", "rated", "dismissed", "seen", "comments",
        }
        assert workbook["queries"]["B2"].value == "battery"
        assert workbook["comments"]["B2"].value == "Relevant document"
    finally:
        workbook.close()


def test_zip_reports_delivered_and_missing_media(dossier_data, monkeypatch):
    biblio = Mock(return_value=b"<biblio/>")
    register = Mock(side_effect=HTTPException(404))
    monkeypatch.setattr(export, "get_ops_biblio_data", biblio)
    monkeypatch.setattr(export, "ops_register", register)

    options = munchify({
        "report": {"xlsx": False, "pdf": False, "csv": False, "json": False},
        "media": {
            "pdf": False, "biblio": True, "description": False,
            "claims": False, "register": True, "family": False,
        },
    })
    client = Mock()

    payload = Dossier(dossier_data).to_zip(client=client, options=options)

    with ZipFile(BytesIO(payload)) as archive:
        assert archive.read("media/xml/EP0007054A1.biblio.xml") == b"<biblio/>"
        assert "media/xml/EP0007054A1.register.xml" not in archive.namelist()
        report = archive.read("media/xml/@report.txt").decode("utf-8")
        assert "Delivered artifacts (1):" in report
        assert "Missing artifacts (1):" in report
        assert "biblio" in report
        assert "register" in report

    biblio.assert_called_once_with(client, "publication", "EP0007054A1", xml=True)
    register.assert_called_once_with(client, "publication", "EP0007054A1", xml=True)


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

    monkeypatch.setattr(export, "DossierXlsx", StubXlsx)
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
        else:
            assert archive.read("report/@dossier.pdf") == b"pdf"


@pytest.mark.parametrize(
    "odt_selected",
    [True, False, None],
    ids=["selected", "unselected", "omitted"],
)
def test_zip_odt_report(dossier_data, monkeypatch, odt_selected):
    from xml.etree import ElementTree

    from patzilla.navigator.dossier import text as dossier_module

    biblio = """\
<exchange-documents xmlns="http://www.epo.org/exchange">
  <exchange-document>
    <bibliographic-data>
      <invention-title lang="en">A test invention</invention-title>
    </bibliographic-data>
    <abstract lang="en"><p>Test abstract</p></abstract>
  </exchange-document>
</exchange-documents>
"""
    get_biblio = Mock(return_value=biblio)
    client = Mock()
    monkeypatch.setattr(dossier_module, "get_ops_biblio_data", get_biblio)
    monkeypatch.setattr(
        dossier_module, "ops_family_members", Mock(return_value=SimpleNamespace(items=[]))
    )
    monkeypatch.setattr(dossier_module, "get_ops_image", Mock(side_effect=HTTPException(404)))

    report = {"xlsx": False, "pdf": False, "csv": True, "json": False}
    if odt_selected is not None:
        report["odt"] = odt_selected

    options = munchify({
        "report": report,
        "media": {
            "pdf": False, "biblio": False, "description": False,
            "claims": False, "register": False, "family": False,
        },
    })

    payload = Dossier(dossier_data).to_zip(client=client, options=options)

    with ZipFile(BytesIO(payload)) as archive:
        assert b"EP0007054A1" in archive.read("report/csv/02-documents.csv")
        odt_name = "report/@dossier.odt"

        if odt_selected:
            with ZipFile(BytesIO(archive.read(odt_name))) as odt:
                assert odt.read("mimetype") == b"application/vnd.oasis.opendocument.text"
                content = ElementTree.fromstring(odt.read("content.xml"))
                text = " ".join(content.itertext())
                assert "Test project" in text
                assert "A test invention" in text
                assert "Relevant document" in text
            get_biblio.assert_called_once_with(client, "publication", "EP0007054A1", xml=True)
        else:
            assert odt_name not in archive.namelist()
            get_biblio.assert_not_called()
