# -*- coding: utf-8 -*-
import json
from collections import OrderedDict
from datetime import date
from types import SimpleNamespace
from typing import Any, cast
from unittest.mock import MagicMock, Mock

import pytest
from bs4 import BeautifulSoup

from patzilla.access.dpma import dpmaregister
from patzilla.access.dpma.dpmaregister import (
    Document,
    DpmaRegisterAccess,
    DpmaRegisterHtmlDocument,
    DpmaRegisterXmlDocument,
    NoResults,
    ResultEntry,
    UnknownFormat,
    access_register,
    display_document,
)


HTML_DOCUMENT = """
<html><body>
    <table id="verfahrensdaten_tabelle">
        <tr><td data-th="Field">Value</td></tr>
        <tr>
            <td data-th="Other">
                Other value
                <div class="objektblaettern">remove</div>
                <a class="button" href="#">button</a>
                <br clear="none"/>
                <div class="clearer"></div>
                <p style="clear:both"></p>
                <div class="t-invisible">hidden</div>
                <div class="regauskunft">notice</div>
                <a href="./register:hideverfahrenstabelle1">hide</a>
                <a class="hidden">hidden link</a>
            </td>
        </tr>
    </table>
    <a href="./PatSchrifteneinsicht?x"><img src="image.png"/></a>
    <a href="./register:sortVerfahrensUebersicht">Sorted register</a>
</body></html>
"""

HTML_TABLES = """
<html><body>
<table>
    <tr><td data-th="Publication number">DE102012009645A1</td></tr>
    <tr></tr>
</table>
<table>
    <tr><td data-th="Event">Granted</td></tr>
</table>
</body></html>
"""

ST36_XML = """<?xml version="1.0" encoding="UTF-8"?>
<dpma-patent-document>
  <bibliographic-data>
    <publication-references>
      <publication-reference>
        <document-id>
          <country>DE</country>
          <doc-number>102012009645</doc-number>
          <kind>A1</kind>
          <date>20140101</date>
        </document-id>
      </publication-reference>
    </publication-references>
    <application-reference>
      <document-id>
        <country>DE</country>
        <doc-number>102012009645</doc-number>
        <kind>A</kind>
        <date>20120101</date>
      </document-id>
    </application-reference>
    <invention-title lang="de">Titel</invention-title>
    <classifications-ipcr>
      <classification-ipcr><text>G01F</text></classification-ipcr>
    </classifications-ipcr>
    <pct-or-regional-filing-data>
      <document-id><country>WO</country><doc-number>1</doc-number></document-id>
    </pct-or-regional-filing-data>
    <pct-or-regional-publishing-data>
      <document-id><country>WO</country><doc-number>2</doc-number></document-id>
    </pct-or-regional-publishing-data>
    <parties>
      <applicants>
        <applicant>
          <addressbook>
            <name>ACME</name>
            <text>ACME</text>
            <address>
              <country>DE</country>
              <address-1>Street</address-1>
              <address-2>City</address-2>
            </address>
          </addressbook>
        </applicant>
      </applicants>
      <inventors>
        <inventor>
          <addressbook>
            <name>Jane</name>
            <text>Jane</text>
            <address><country>DE</country><address-1>Street</address-1></address>
          </addressbook>
        </inventor>
      </inventors>
      <agents>
        <agent>
          <addressbook>
            <name>Agent</name>
            <text>Agent</text>
            <address><country>DE</country></address>
          </addressbook>
        </agent>
      </agents>
      <correspondence-address>
        <addressbook>
          <name>Correspondent</name>
          <text>Correspondent</text>
          <address><country>DE</country></address>
        </addressbook>
      </correspondence-address>
    </parties>
    <priority-claims>
      <priority-claim>
        <document-id>
          <country>DE</country><doc-number>1</doc-number><kind>A1</kind><date>20110101</date>
        </document-id>
      </priority-claim>
    </priority-claims>
    <designation-of-states>
      <designation-pct>
        <regional><country>DE</country><country>FR</country></regional>
      </designation-pct>
    </designation-of-states>
    <references-cited>
      <citation>
        <patcit>
          <document-id><doc-number>EP123</doc-number></document-id>
        </patcit>
      </citation>
    </references-cited>
    <office-specific-bib-data>
      <status>active</status>
    </office-specific-bib-data>
  </bibliographic-data>
  <events>
    <event-data>
      <date-of-procedural-status>20200101</date-of-procedural-status>
      <code>X</code>
    </event-data>
  </events>
</dpma-patent-document>
"""


def make_access():
    access = DpmaRegisterAccess()
    access.browser = MagicMock()
    return access


def test_start_http_session():
    access = make_access()
    access.response = None
    access.browser.open.return_value = "response"

    access.start_http_session()
    assert access.response == "response"
    assert access.http_session_valid is True
    access.browser.open.assert_called_once_with(access.searchurl + "?lang=en")

    access.browser.open.reset_mock()
    access.start_http_session()
    access.browser.open.assert_not_called()


def test_get_document_url(monkeypatch):
    access = make_access()
    monkeypatch.setattr(
        access,
        "resolve_file_reference",
        lambda patent: ResultEntry(reference="E954800058", label=patent),
    )

    url = access.get_document_url.__wrapped__(access, "EP666666")
    assert url == access.accessurl.format(number="E954800058", language="en")


def test_fetch(monkeypatch):
    access = make_access()
    document = SimpleNamespace(
        meta=SimpleNamespace(reference="E1"),
        response=SimpleNamespace(text="<html/>"),
        url_html="html",
        url_pdf="pdf",
    )
    monkeypatch.setattr(access, "search_and_fetch", lambda patent, language: document)

    result = access.fetch.__wrapped__(access, "EP1")
    assert isinstance(result, DpmaRegisterHtmlDocument)
    assert result.identifier == "E1"
    assert result.html == "<html/>"

    monkeypatch.setattr(access, "search_and_fetch", lambda patent, language: None)
    assert access.fetch.__wrapped__(access, "EP1") is None


@pytest.mark.parametrize("href,prefix", [("/register?AKZ=x", DpmaRegisterAccess.hosturl), ("./register?AKZ=x", DpmaRegisterAccess.baseurl)])
def test_fetch_st36xml(monkeypatch, href, prefix):
    access = make_access()
    soup = BeautifulSoup('<a name="st36xml" href="{}">ST-36</a>'.format(href), "lxml")
    document = SimpleNamespace(response=SimpleNamespace(soup=soup))
    monkeypatch.setattr(access, "search_and_fetch", lambda patent, language: document)
    access.browser.open.return_value = "xml-response"

    result = access.fetch_st36xml.__wrapped__(access, "EP1")
    assert result == "xml-response"
    assert access.browser.open.call_args.args[0] == prefix + href


def test_fetch_st36xml_missing(monkeypatch):
    access = make_access()
    monkeypatch.setattr(access, "search_and_fetch", lambda patent, language: None)
    assert access.fetch_st36xml.__wrapped__(access, "EP1") is None


def test_fetch_pdf(monkeypatch):
    access = make_access()
    monkeypatch.setattr(access, "search_and_fetch", lambda patent, language: object())
    access.browser.download_link.return_value = "pdf-response"

    assert access.fetch_pdf.__wrapped__(access, "EP1") == "pdf-response"
    access.browser.download_link.assert_called_once_with("register/PAT_.*VIEW=pdf")

    monkeypatch.setattr(access, "search_and_fetch", lambda patent, language: None)
    assert access.fetch_pdf.__wrapped__(access, "EP1") is None


def test_search_first(monkeypatch):
    access = make_access()
    entry = ResultEntry(reference="E1")
    monkeypatch.setattr(access, "search_patent_smart", lambda patent: [entry])
    assert access.search_first("EP1") is entry

    monkeypatch.setattr(access, "search_patent_smart", lambda patent: [])
    assert access.search_first("EP1") is None


def test_search_and_fetch(monkeypatch):
    access = make_access()
    entry = ResultEntry(reference="E1")
    document = Document(meta=cast(Any, entry))
    monkeypatch.setattr(access, "resolve_file_reference", lambda patent: entry)
    monkeypatch.setattr(access, "fetch_reference", lambda result, language: document)
    assert access.search_and_fetch("EP1") is document

    monkeypatch.setattr(access, "resolve_file_reference", lambda patent: None)
    assert access.search_and_fetch("EP1") is None


def test_resolve_file_reference(monkeypatch):
    access = make_access()
    monkeypatch.setattr(dpmaregister, "dpma_file_number", lambda patent: "E954800058")
    result = access.resolve_file_reference("DE102012009645")
    assert result.reference == "E954800058"

    entry = ResultEntry(reference="E1")
    monkeypatch.setattr(access, "search_first", lambda patent: entry)
    assert access.resolve_file_reference("EP666666") is entry

    monkeypatch.setattr(access, "search_first", lambda patent: None)
    assert access.resolve_file_reference("EP1") is None


def test_search_patent_smart(monkeypatch):
    access = make_access()

    entries = [ResultEntry(reference="E1", label="DE1"), ResultEntry(reference="P1", label="DE2")]
    monkeypatch.setattr(access, "search_patent", lambda patent: entries)
    assert access.search_patent_smart("DE1") == [entries[1]]

    entries = [ResultEntry(reference="1", label="PCT/EP1"), ResultEntry(reference="2", label="WO2")]
    monkeypatch.setattr(access, "search_patent", lambda patent: entries)
    assert access.search_patent_smart("WO1") == [entries[0]]

    monkeypatch.setattr(access, "search_patent", lambda patent: [])
    assert access.search_patent_smart("EP1") == []

    monkeypatch.setattr(access, "search_patent", lambda patent: entries)
    assert access.search_patent_smart("EP1") == entries


def test_search_patent_detail_redirect(monkeypatch):
    access = make_access()
    access.response = SimpleNamespace(text="")
    monkeypatch.setattr(access, "start_http_session", Mock())
    monkeypatch.setattr(dpmaregister.time, "sleep", lambda seconds: None)
    access.browser.get_url.return_value = "/DPMAregister/pat/register?AKZ=E1"
    response = SimpleNamespace(soup=Mock())
    response.soup.find.return_value = "link"
    access.browser.submit_selected.return_value = response
    monkeypatch.setattr(access, "parse_reference_link", lambda link, patent: ("E1", "Label"))

    result = access.search_patent("EP1")
    assert result == [ResultEntry(reference="E1", label=None)]
    access.browser.select_form.assert_called_once_with(selector="#form")


def test_search_patent_waf(monkeypatch):
    access = make_access()
    access.response = SimpleNamespace(text="prefix /TSPD suffix")
    monkeypatch.setattr(access, "start_http_session", Mock())
    monkeypatch.setattr(dpmaregister.time, "sleep", lambda seconds: None)

    with pytest.raises(ValueError, match="F5 Advanced WAF"):
        access.search_patent("EP1")


def test_search_patent_no_results(monkeypatch):
    access = make_access()
    access.response = SimpleNamespace(text="")
    monkeypatch.setattr(access, "start_http_session", Mock())
    monkeypatch.setattr(dpmaregister.time, "sleep", lambda seconds: None)
    access.browser.get_url.return_value = "/trefferliste"
    access.browser.submit_selected.return_value = SimpleNamespace(text="<span>0 result/s</span>")

    with pytest.raises(NoResults):
        access.search_patent("EP1")


def test_search_patent_result_list(monkeypatch):
    access = make_access()
    access.response = SimpleNamespace(text="")
    monkeypatch.setattr(access, "start_http_session", Mock())
    monkeypatch.setattr(dpmaregister.time, "sleep", lambda seconds: None)
    access.browser.get_url.return_value = "/trefferliste"
    first = SimpleNamespace(find=lambda name: "link1")
    second = SimpleNamespace(find=lambda name: "link2")
    response = SimpleNamespace(text="", soup=SimpleNamespace(find_all=lambda *args: [first, second]))
    access.browser.submit_selected.return_value = response
    monkeypatch.setattr(
        access,
        "parse_reference_link",
        Mock(side_effect=[("R1", "L1"), ("R2", "L2")]),
    )

    result = access.search_patent("EP1")
    assert result == [ResultEntry(reference="R1", label="L1"), ResultEntry(reference="R2", label="L2")]


def test_parse_reference_link():
    access = make_access()
    link = BeautifulSoup('<a href="https://example.org?AKZ=E123&amp;x=1">Label</a>', "lxml").find("a")
    assert access.parse_reference_link(link, "EP1") == ("E123", "Label")

    link = BeautifulSoup('<a href="https://example.org/no-reference">Label</a>', "lxml").find("a")
    with pytest.raises(Exception, match="Could not parse document reference"):
        access.parse_reference_link(link, "EP1")


def test_fetch_reference(monkeypatch):
    access = make_access()
    monkeypatch.setattr(access, "start_http_session", Mock())
    access.browser.open.return_value = "response"
    entry = ResultEntry(reference="E1")

    document = access.fetch_reference(entry, "en")
    assert document.meta is entry
    assert document.response == "response"
    assert document.url_html == access.accessurl.format(number="E1", language="en")
    assert document.url_pdf == access.pdfurl.format(number="E1", today=date.today().isoformat())


def test_dump_response(capsys):
    access = make_access()
    access.dump_response(SimpleNamespace(url="url", headers={"X": "1"}, text="body"), dump_metadata=True)
    output = capsys.readouterr().out
    assert "url: url" in output
    assert "headers: {'X': '1'}" in output
    assert "body" in output

    access.dump_response(SimpleNamespace(text="body-only"))
    assert capsys.readouterr().out == "body-only\n"


def test_html_document_basics():
    document = DpmaRegisterHtmlDocument("EP1", html="<html/>", url_html="html", url_pdf="pdf")
    assert document.identifier == "EP1"
    assert document.html == "<html/>"
    assert document.url_html == "html"
    assert document.url_pdf == "pdf"
    assert str(document) == "EP1:\nNone"

    source = SimpleNamespace(
        meta=SimpleNamespace(reference="E1"),
        response=SimpleNamespace(text="<html/>"),
        url_html="html",
        url_pdf="pdf",
    )
    assert DpmaRegisterHtmlDocument.from_result_document(source).identifier == "E1"


def test_html_compact():
    document = DpmaRegisterHtmlDocument(
        "EP1", html=HTML_DOCUMENT, url_html="https://example.org/html", url_pdf="https://example.org/pdf"
    )
    payload = document.html_compact()
    assert "Quelle:" in payload
    assert "https://example.org/html" in payload
    assert "https://example.org/pdf" in payload
    assert "Value" in payload
    assert "remove" not in payload
    assert "hidden link" not in payload


def test_html_compact_errors():
    with pytest.raises(ValueError, match="No HTML document"):
        DpmaRegisterHtmlDocument("EP1").html_compact()

    with pytest.raises(ValueError, match="Unable to extract"):
        DpmaRegisterHtmlDocument("EP1", html="<html/>").html_compact()


def test_html_parse_and_asdict():
    document = DpmaRegisterHtmlDocument("EP1", html=HTML_TABLES)
    asdict = document.asdict()
    assert asdict["biblio"] == [[("Publication number", "DE102012009645A1")]]
    assert asdict["events"] == [[("Event", "Granted")]]

    payload = json.loads(document.asjson())
    assert payload["biblio"] == [[["Publication number", "DE102012009645A1"]]]

    with pytest.raises(ValueError, match="No HTML document"):
        DpmaRegisterHtmlDocument("EP1").parse_html()

    with pytest.raises(ValueError, match="No table found"):
        DpmaRegisterHtmlDocument("EP1", html="<html/>").parse_html()


def test_soup_parse_table():
    document = DpmaRegisterHtmlDocument("EP1")
    table = BeautifulSoup(
        "<table><tr></tr><tr><td data-th='Name'>Value</td></tr></table>", "lxml"
    ).find("table")
    assert document.soup_parse_table(table) == [[("Name", "Value")]]


def test_xml_convert_helpers():
    document = DpmaRegisterXmlDocument(ST36_XML)
    assert document.convert_list(None) == []
    assert document.convert_list([None, {}, {"$": "value"}]) == ["value"]
    assert document.convert_list({"name": {"$": "ACME"}}) == [OrderedDict({"name": "ACME"})]
    assert document.convert_dict(None) == {}
    assert document.convert_dict({"name": {"$": "ACME"}, "nested": {"value": {"$": "1"}}, "a-b": "c"}) == OrderedDict(
        [("name", "ACME"), ("nested", OrderedDict([("value", "1")])), ("a_b", "c")]
    )
    assert document.query_data(dpmaregister.JsonPointer("/does-not-exist")) is None
    assert document.decode_parties(dpmaregister.JsonPointer("/does-not-exist")) == []


def test_xml_decode_document():
    document = DpmaRegisterXmlDocument(ST36_XML)
    assert document.decode() is document

    assert document.title == {"lang": "de", "text": "Titel"}
    assert document.application_reference[0]["country"] == "DE"
    assert document.publication_reference[0]["kind"] == "A1"
    assert document.classifications["ipcr"] == [{"text": "G01F"}]
    assert document.pct_or_regional_data["filing"] == [{"country": "WO", "doc_number": "1"}]
    assert document.applicants[0]["name"] == "ACME"
    assert document.applicants[0]["address"] == ["Street", "City"]
    assert document.inventors[0]["name"] == "Jane"
    assert document.agents[0]["name"] == "Agent"
    assert document.correspondents[0]["name"] == "Correspondent"
    assert document.priority_claims[0]["document_id"]["country"] == "DE"
    assert document.designated_states == ["DE", "FR"]
    assert document.references_cited == ["EP123"]
    assert document.office_specific_bibdata == {"status": "active"}
    assert document.events[0]["code"] == "X"

    asdict = document.asdict()
    assert asdict["title"] == {"lang": "de", "text": "Titel"}
    assert "_xml" not in asdict
    assert "_data" not in asdict

    raw = DpmaRegisterXmlDocument(ST36_XML).decode_badgerfish()
    assert "dpma-patent-document" in raw._data


class FakeRegister:
    baseurl = "https://register.dpma.de/DPMAregister/pat/"

    def fetch_st36xml(self, document_number, language):
        return SimpleNamespace(text=ST36_XML)

    def fetch(self, document_number, language):
        return DpmaRegisterHtmlDocument(
            "EP1",
            html=HTML_DOCUMENT,
            url_html="https://example.org/html",
            url_pdf="https://example.org/pdf",
        )

    def fetch_pdf(self, document_number, language):
        return SimpleNamespace(text="pdf-content")

    def get_document_url(self, document_number, language):
        return "https://example.org/document"


def test_access_register_formats(monkeypatch):
    monkeypatch.setattr(dpmaregister, "DpmaRegisterAccess", FakeRegister)

    assert access_register("EP1", "xml") == ST36_XML
    assert "dpma-patent-document" in access_register("EP1", "json-raw")
    payload = json.loads(access_register("EP1", "json"))
    assert payload["title"] == {"lang": "de", "text": "Titel"}
    assert access_register("EP1", "html").strip().startswith("<html>")
    assert "Quelle:" in access_register("EP1", "html-compact")
    assert access_register("EP1", "pdf") == "pdf-content"
    assert access_register("EP1", "url") == "https://example.org/document"

    with pytest.raises(UnknownFormat):
        access_register("EP1", "unknown")


def test_access_register_html_compact_no_result(monkeypatch):
    class EmptyRegister(FakeRegister):
        def fetch(self, document_number, language):
            return None

    monkeypatch.setattr(dpmaregister, "DpmaRegisterAccess", EmptyRegister)
    with pytest.raises(NoResults):
        access_register("EP1", "html-compact")


def test_display_document(capsys):
    with pytest.raises(KeyError):
        display_document(None)

    document = DpmaRegisterHtmlDocument(
        "EP1",
        html=HTML_DOCUMENT,
        url_html="https://example.org/html",
        url_pdf="https://example.org/pdf",
    )
    document.html_compact = Mock(return_value="compact-html")
    document.asjson = Mock(return_value='{"biblio": [], "events": []}')
    display_document(document)
    output = capsys.readouterr().out
    assert "compact-html" in output
    assert '"biblio"' in output
    assert '"events"' in output


def test_run(monkeypatch, capsys):
    options = {"fetch": True, "<document-number>": "EP1", "--format": "xml"}
    monkeypatch.setattr(dpmaregister, "docopt", lambda *args, **kwargs: options)
    monkeypatch.setattr(dpmaregister, "boot_logging", Mock())
    access = Mock(return_value="payload")
    monkeypatch.setattr(dpmaregister, "access_register", access)

    dpmaregister.run()
    assert capsys.readouterr().out == "payload\n"

    monkeypatch.setattr(dpmaregister, "access_register", Mock(side_effect=NoResults("missing")))
    with pytest.raises(SystemExit) as exc_info:
        dpmaregister.run()
    assert exc_info.value.code == 1

    options["fetch"] = False
    dpmaregister.run()
