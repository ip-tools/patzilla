import csv
import json
from io import BytesIO, StringIO
from unittest.mock import Mock
from zipfile import ZipFile

from munch import munchify
from starlette.exceptions import HTTPException

from patzilla.navigator import export
from patzilla.navigator.export import Dossier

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


def test_blank_query_datasource_is_normalized(dossier_data):
    dossier_data["queries"][0]["datasource"] = "   "

    dossier = Dossier(dossier_data)

    assert dossier.metadata["datasource_list"] == "unknown datasource"
    assert list(dossier.df_queries["datasource"]) == ["unknown datasource"]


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
