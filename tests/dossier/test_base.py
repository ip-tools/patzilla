import csv
from io import StringIO

from patzilla.navigator.dossier.base import Dossier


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
