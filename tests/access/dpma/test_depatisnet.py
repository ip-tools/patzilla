# -*- coding: utf-8 -*-
import urllib.error
from email.message import Message
from types import SimpleNamespace
from unittest.mock import MagicMock, Mock

import pytest

from patzilla.access.dpma import depatisnet
from patzilla.access.dpma.depatisnet import (
    DPMADepatisnetSearchResponse,
    DpmaDepatisnetAccess,
    excel_to_dict,
)
from patzilla.util.data.container import SmartMunch


class FakeHTTPResponse:
    def __init__(self, payload):
        self.payload = payload

    def read(self):
        return self.payload


def make_access():
    access = DpmaDepatisnetAccess()
    access.browser = MagicMock()
    return access


def test_search_patents_success(monkeypatch):
    access = make_access()
    body = "<html>Result list: 42 hits</html>".encode("iso-8859-1")
    access.browser.submit.return_value = FakeHTTPResponse(body)
    access.browser.open.side_effect = [None, FakeHTTPResponse(b"xls")]
    monkeypatch.setattr(access, "read_xls_response", lambda response: [{"pubnumber": "EP1"}])

    result = access.search_patents("pn=EP666666", options={"sorting": {"field": "pd", "order": "desc"}})

    assert result.meta.navigator.count_total == 42
    assert result.meta.navigator.count_page == 1
    assert result.numbers == ["EP0000001"]
    access.browser.select_form.assert_called_once_with(nr=0)
    assert access.browser.__setitem__.call_args_list[0].args == ("query", "pn=EP666666")
    assert any(call.args == ("sf", ["pd"]) for call in access.browser.__setitem__.call_args_list)
    assert any(call.args == ("so", ["desc"]) for call in access.browser.__setitem__.call_args_list)


def test_search_patents_ikofax_and_total_hits(monkeypatch):
    access = make_access()
    body = "<html>Total hits: 12</html>".encode("iso-8859-1")
    access.browser.submit.return_value = FakeHTTPResponse(body)
    access.browser.open.side_effect = [None, FakeHTTPResponse(b"xls")]
    monkeypatch.setattr(access, "find_errors", lambda body: "Total hits: 12")
    monkeypatch.setattr(access, "read_xls_response", lambda response: [])

    result = access.search_patents("q", options={"syntax": "ikofax"})
    assert access.browser.open.call_args_list[0].args[0] == access.searchurl_ikofax
    assert result.meta.navigator.count_total == 12


def test_search_patents_no_results(monkeypatch):
    access = make_access()
    body = "<html>did not match any documents</html>".encode("iso-8859-1")
    access.browser.submit.return_value = FakeHTTPResponse(body)
    monkeypatch.setattr(access, "find_errors", lambda body: "")

    result = access.search_patents("q")
    assert result.meta.navigator.count_total == 0
    assert result.details == []
    assert access.browser.open.call_count == 1


def test_search_patents_remove_and_replace_family(monkeypatch):
    for option, link in [("feature_family_remove", "content=removefam"), ("feature_family_replace", "content=replacefam")]:
        access = make_access()
        body = b"<html>Result list: 1 hits</html>"
        access.browser.submit.return_value = FakeHTTPResponse(body)
        access.browser.follow_link.return_value = FakeHTTPResponse(body)
        access.browser.open.side_effect = [None, FakeHTTPResponse(b"xls")]
        monkeypatch.setattr(access, "find_errors", lambda body: "")
        monkeypatch.setattr(access, "read_xls_response", lambda response: [])

        access.search_patents("q", options={option: True})
        assert access.browser.follow_link.call_args.kwargs["url_regex"].pattern in link


def test_search_patents_missing_search_url():
    access = make_access()
    access.searchurl_cql = None
    with pytest.raises(ValueError, match="search URL"):
        access.search_patents("q")


def test_search_patents_open_error():
    access = make_access()
    access.browser.open.side_effect = urllib.error.HTTPError("url", 500, "error", Message(), None)
    with pytest.raises(urllib.error.HTTPError):
        access.search_patents("q")
    access.browser.close.assert_called_once_with()


def test_search_patents_missing_xls_url(monkeypatch):
    access = make_access()
    body = b"<html>Result list: 1 hits</html>"
    access.browser.submit.return_value = FakeHTTPResponse(body)
    monkeypatch.setattr(access, "find_errors", lambda body: "")
    access.xlsurl = None

    with pytest.raises(ValueError, match="XLS URL"):
        access.search_patents("q")


def test_search_patents_xls_error(monkeypatch):
    access = make_access()
    body = b"<html>Result list: 1 hits</html>"
    access.browser.submit.return_value = FakeHTTPResponse(body)
    access.browser.open.side_effect = [None, RuntimeError("xls failed")]
    monkeypatch.setattr(access, "find_errors", lambda body: "")

    with pytest.raises(RuntimeError, match="xls failed"):
        access.search_patents("q")


def test_find_errors_empty_body():
    access = make_access()
    with pytest.raises(SyntaxError, match="Empty response"):
        access.find_errors("")
    access.browser.close.assert_called_once_with()


def test_find_errors_normal_body():
    access = make_access()
    assert access.find_errors("<html>all good</html>") == ""


def test_find_errors_with_error_box():
    access = make_access()
    body = """
    <html><div id="errormsg">
      <a href="#">link</a>
      <p class="headline">Invalid query</p>
      <p>Details</p>
    </div></html>
    """
    message = access.find_errors(body)
    assert "Invalid query" in message


def test_find_errors_raises_syntax_error():
    access = make_access()
    body = """
    <html><div id="errormsg"><p class="headline">Invalid query</p></div>
    An error has occurred</html>
    """
    with pytest.raises(SyntaxError) as exc_info:
        access.find_errors(body)
    assert "Upstream service" in str(exc_info.value)


class FakeSheet:
    def __init__(self, rows):
        self.rows = rows
        self.nrows = len(rows)
        self.ncols = len(rows[0]) if rows else 0

    def cell(self, row, col):
        return SimpleNamespace(value=self.rows[row][col])


def test_excel_to_dict_without_status_row(monkeypatch):
    sheet = FakeSheet([["Publication number", "Title"], ["EP1", "Title 1"], ["EP2", "Title 2"]])
    monkeypatch.setattr(
        depatisnet,
        "open_workbook",
        lambda file_contents: SimpleNamespace(sheet_by_index=lambda index: sheet),
    )

    data = excel_to_dict(b"payload")
    assert data == [
        {"Publication number": "EP1", "Title": "Title 1"},
        {"Publication number": "EP2", "Title": "Title 2"},
    ]


def test_excel_to_dict_with_status_row(monkeypatch):
    sheet = FakeSheet(
        [
            ["Search query: pn=EP1 Status: today", ""],
            ["Publication number", "Title"],
            ["EP1", "Title 1"],
        ]
    )
    monkeypatch.setattr(
        depatisnet,
        "open_workbook",
        lambda file_contents: SimpleNamespace(sheet_by_index=lambda index: sheet),
    )

    data = excel_to_dict(b"payload")
    assert data == [{"Publication number": "EP1", "Title": "Title 1"}]


def test_read_xls_response(monkeypatch):
    rows = [
        {
            "Publication number": "EP1",
            "Publication date": "Aug 9, 1995",
            "Application date": "Jan 2, 1990",
            "Title": "Title",
            "Applicant/owner": "ACME",
            "Inventor": "Jane",
        },
        {
            "Publication number": "EP2",
            "Publication date": "",
            "Application date": "",
            "Title": "Title 2",
            "Applicant/owner": "",
            "Inventor": "",
        },
    ]
    monkeypatch.setattr(depatisnet, "excel_to_dict", lambda payload: rows)
    access = make_access()

    result = access.read_xls_response(SimpleNamespace(read=lambda: b"payload"))
    assert result[0]["pubnumber"] == "EP1"
    assert result[0]["pubdate"] == "1995-08-09"
    assert result[0]["appdate"] == "1990-01-02"
    assert result[1]["pubdate"] is None

    # A row without the required columns raises a KeyError.
    monkeypatch.setattr(depatisnet, "excel_to_dict", lambda payload: [{"other": "value"}])
    with pytest.raises(KeyError):
        access.read_xls_response(SimpleNamespace(read=lambda: b"payload"))


def test_depma_search_response():
    data = {
        "hits": 1,
        "results": [{"pubnumber": "EP666666B1", "title": "Title"}],
        "query": "pn=EP666666",
        "message": "notice",
    }
    response = DPMADepatisnetSearchResponse(
        data,
        options=SmartMunch({"max_hits": 100}),
    )

    assert response.meta.upstream.name == "depatisnet"
    assert response.meta.navigator.count_total == 1
    assert response.meta.navigator.count_page == 1
    assert response.output.navigator.user_info["message"] == "notice"
    assert response.documents[0]["publication_number"] == "EP0666666B1"
    assert response.document_to_number({"pubnumber": "EP1"}) == "EP1"

    with pytest.raises(NotImplementedError):
        response.document_to_family_id({"pubnumber": "EP1"})

    response.remove_family_members()
