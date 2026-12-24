# -*- coding: utf-8 -*-
import json
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from epo_ops.exceptions import InvalidConstituent, InvalidRange
from simplejson.scanner import JSONDecodeError
from starlette.exceptions import HTTPException

from patzilla.access.epo.ops import api
from patzilla.access.generic.exceptions import NoResultsException, ServiceError
from patzilla.util.data.container import SmartMunch, jpath


def fake_response(
    payload=None,
    status=200,
    content_type="application/json",
    text="",
    content=b"",
    headers=None,
    reason="OK",
    url="https://ops.example/resource",
):
    response_headers = {"content-type": content_type}
    if headers:
        response_headers.update(headers)
    return SimpleNamespace(
        status_code=status,
        headers=response_headers,
        json=Mock(return_value=payload),
        text=text or json.dumps(payload or {}),
        content=content,
        reason=reason,
        url=url,
    )


def fake_client():
    client = SimpleNamespace()
    client.accept_type = "application/json"
    client.metrics_manager = Mock()
    client.userid = "user-1"
    return client


def test_ops_client_context():
    client = fake_client()
    with api.ops_client(client, xml=True) as ops:
        assert ops is client
        assert client.accept_type == "application/xml"
    assert client.accept_type == "application/json"

    with pytest.raises(RuntimeError):
        with api.ops_client(client, xml=False):
            raise RuntimeError("inside")
    assert client.accept_type == "application/json"


def test_ops_published_data_search_real_json():
    client = fake_client()
    payload = {"ops:world-patent-data": {"ops:biblio-search": {"@total-result-count": "3"}}}
    response = fake_response(payload)
    client.published_data_search = Mock(return_value=response)

    result = api.ops_published_data_search_real(client, "biblio", "pn=EP1", "1-10")
    assert result == payload
    client.published_data_search.assert_called_once_with(
        "pn=EP1", range_begin=1, range_end=10, constituents=["biblio"]
    )
    client.metrics_manager.measure_upstream.assert_not_called()


def test_ops_published_data_search_real_empty_constituents():
    """Verify empty search constituents are passed as an empty list."""
    client = fake_client()
    payload = {"ops:world-patent-data": {"ops:biblio-search": {"@total-result-count": "3"}}}
    client.published_data_search = Mock(return_value=fake_response(payload))

    api.ops_published_data_search_real(client, "", "pn=EP1", "1-10")
    client.published_data_search.assert_called_once_with(
        "pn=EP1", range_begin=1, range_end=10, constituents=[]
    )


def test_ops_published_data_search_real_comma_separated_constituents():
    """Verify comma-separated search constituents are normalized into a list."""
    client = fake_client()
    payload = {"ops:world-patent-data": {"ops:biblio-search": {"@total-result-count": "3"}}}
    client.published_data_search = Mock(return_value=fake_response(payload))

    api.ops_published_data_search_real(client, "abstract,biblio", "pn=EP1", "1-10")
    client.published_data_search.assert_called_once_with(
        "pn=EP1", range_begin=1, range_end=10, constituents=["abstract", "biblio"]
    )


def test_ops_published_data_search_real_empty():
    client = fake_client()
    payload = {"ops:world-patent-data": {"ops:biblio-search": {"@total-result-count": "0"}}}
    client.published_data_search = Mock(return_value=fake_response(payload))

    with pytest.raises(NoResultsException):
        api.ops_published_data_search_real(client, "biblio", "pn=EP1", "1-10")


def test_ops_published_data_search_real_xml():
    client = fake_client()
    client.published_data_search = Mock(
        return_value=fake_response(content_type="text/xml", text="<xml/>")
    )
    assert api.ops_published_data_search_real(client, "biblio", "q", "1-1") is None


def assert_ops_search_error(error, status_code, reason, url, code, message):
    detail = str(error)
    assert f"{status_code} {reason}" in detail
    assert '<fault xmlns="http://ops.epo.org">' in detail
    assert f"<code>{code}</code>" in detail
    assert f"<message>{message}</message>" in detail

    envelope = error.envelope
    assert jpath("/status", envelope) == "error"
    assert jpath("/errors/0/name", envelope) == "http-response"
    assert jpath("/errors/0/location", envelope) == "ops-search"
    assert jpath("/errors/0/description/status_code", envelope) == status_code
    assert jpath("/errors/0/description/reason", envelope) == reason
    assert jpath("/errors/0/description/url", envelope) == url
    assert jpath("/errors/0/description/headers/x-api", envelope) == "ops-v3.2"
    assert jpath("/errors/0/description/headers/content-type", envelope).startswith(
        "application/xml"
    )


def test_ops_published_data_search_not_found_envelope():
    client = fake_client()
    fault = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<fault xmlns="http://ops.epo.org">'
        "<code>SERVER.EntityNotFound</code>"
        "<message>No results found</message>"
        "</fault>"
    )
    response = fake_response(
        status=404,
        reason="Not Found",
        content_type="application/xml",
        text=fault,
        content=fault.encode(),
        headers={"X-API": "ops-v3.2"},
        url="https://ops.epo.org/3.2/rest-services/published-data/search/full-cycle",
    )
    client.published_data_search = Mock(return_value=response)

    with pytest.raises(ServiceError) as ex:
        api.ops_published_data_search_real(client, "full-cycle", "applicant=foobar", "1-10")

    assert_ops_search_error(
        ex.value,
        404,
        "Not Found",
        "https://ops.epo.org/3.2/rest-services/published-data/search/full-cycle",
        "SERVER.EntityNotFound",
        "No results found",
    )


def test_ops_published_data_search_invalid_index_envelope():
    client = fake_client()
    fault = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<fault xmlns="http://ops.epo.org">'
        "<code>CLIENT.InvalidIndex</code>"
        "<message>The query provided is invalid. Invalid index name foo</message>"
        "</fault>"
    )
    response = fake_response(
        status=400,
        reason="Bad Request",
        content_type="application/xml",
        text=fault,
        content=fault.encode(),
        headers={"X-API": "ops-v3.2"},
        url="https://ops.epo.org/3.2/rest-services/published-data/search/full-cycle",
    )
    client.published_data_search = Mock(return_value=response)

    with pytest.raises(ServiceError) as ex:
        api.ops_published_data_search_real(client, "full-cycle", "foo=bar", "1-10")

    assert_ops_search_error(
        ex.value,
        400,
        "Bad Request",
        "https://ops.epo.org/3.2/rest-services/published-data/search/full-cycle",
        "CLIENT.InvalidIndex",
        "The query provided is invalid. Invalid index name foo",
    )


def make_pubref(country, number, kind):
    return {
        "document-id": [
            {
                "@document-id-type": "docdb",
                "country": {"$": country},
                "doc-number": {"$": number},
                "kind": {"$": kind},
            }
        ]
    }


def make_crawl_chunk(entries, total):
    return {
        "ops:world-patent-data": {
            "ops:biblio-search": {
                "@total-result-count": str(total),
                "ops:search-result": {
                    "ops:publication-reference": entries,
                },
            }
        }
    }


def test_ops_published_data_crawl(monkeypatch):
    monkeypatch.setattr(api.time, "sleep", lambda seconds: None)
    chunks = [
        make_crawl_chunk([make_pubref("EP", "1", "A1"), make_pubref("EP", "2", "A1")], 5),
        make_crawl_chunk([make_pubref("EP", "3", "A1"), make_pubref("EP", "4", "A1")], 5),
        make_crawl_chunk([make_pubref("EP", "5", "A1")], 5),
    ]
    search = Mock(side_effect=chunks)
    monkeypatch.setattr(api, "ops_published_data_search", search)

    result = api.ops_published_data_crawl.__wrapped__(fake_client(), "pub-number", "q", 2)

    assert search.call_args_list[1].args[3] == "3-4"
    assert search.call_args_list[2].args[3] == "5-6"
    assert result["ops:world-patent-data"]["ops:biblio-search"]["@total-result-count"] == "5"
    assert result["ops:world-patent-data"]["ops:biblio-search"]["ops:range"] == {
        "@begin": "1",
        "@end": "5",
    }
    assert result["ops:world-patent-data"]["ops:biblio-search"]["ops:search-result"][
        "publication-numbers"
    ] == ["EP1A1", "EP2A1", "EP3A1", "EP4A1", "EP5A1"]


def test_ops_published_data_crawl_rejects_other_constituents():
    with pytest.raises(ValueError):
        api.ops_published_data_crawl.__wrapped__(fake_client(), "biblio", "q", 2)


@pytest.mark.parametrize("failing_chunk", [0, 1])
def test_ops_published_data_crawl_propagates_search_error(monkeypatch, failing_chunk):
    monkeypatch.setattr(api.time, "sleep", lambda seconds: None)
    error = ServiceError("ops-search", "http-response", {"status_code": 404})
    chunks = [make_crawl_chunk([make_pubref("EP", "1", "A1")], 2), error]
    if failing_chunk == 0:
        chunks = [error]
    search = Mock(side_effect=chunks)
    monkeypatch.setattr(api, "ops_published_data_search", search)

    with pytest.raises(ServiceError) as ex:
        api.ops_published_data_crawl.__wrapped__(fake_client(), "pub-number", "q", 1)

    assert ex.value is error
    assert search.call_count == failing_chunk + 1


def exchange_document(country, number, kind, family_id="1"):
    return {
        "@country": country,
        "@doc-number": number,
        "@kind": kind,
        "@family-id": family_id,
        "bibliographic-data": {
            "publication-reference": {
                "document-id": [
                    {
                        "@document-id-type": "epodoc",
                        "doc-number": {"$": country + number + kind},
                    },
                    {
                        "@document-id-type": "docdb",
                        "country": {"$": country},
                        "doc-number": {"$": number},
                        "kind": {"$": kind},
                        "date": {"$": "20200101"},
                    },
                ]
            }
        },
    }


def test_results_swap_family_members(monkeypatch):
    response = {
        "ops:world-patent-data": {
            "ops:biblio-search": {
                "ops:search-result": {
                    "exchange-documents": [
                        {"exchange-document": [exchange_document("FR", "111", "A1", "fam1")]},
                        {"exchange-document": [exchange_document("DE", "222", "A1", "fam2")]},
                        {"exchange-document": [exchange_document("EP", "444", "A1", "fam3")]},
                        {"exchange-document": [exchange_document("DE", "333", "A1", "fam1")]},
                    ]
                }
            }
        }
    }

    family_one = SimpleNamespace(items=[{"publication": {"number-docdb": "DE333A1"}}])
    family_two = SimpleNamespace(items=[])

    def family_members(client, number):
        if number.startswith("FR"):
            return family_one
        if number.startswith("DE"):
            return family_two
        raise RuntimeError("family unavailable")

    monkeypatch.setattr(api, "ops_family_members", family_members)
    monkeypatch.setattr(
        api,
        "ops_biblio_documents",
        lambda client, number: [exchange_document("DE", "333", "A1", "fam1")],
    )

    result = api.results_swap_family_members("client", response)

    assert isinstance(result, api.OpsFamilyAwareSearchResult)
    assert result.selected_numbers == ["DE333A1", "DE222A1", "EP444A1"]
    assert result.original_numbers == ["FR111A1", "DE222A1", "EP444A1", "DE333A1"]
    chunks = response["ops:world-patent-data"]["ops:biblio-search"]["ops:search-result"]["exchange-documents"]
    assert len(chunks) == 3
    assert chunks[0]["exchange-document"][0]["__meta__"]["swapped"]["canonical"] == "FR111A1"


def test_image_helpers():
    assert api.is_fulldocument({"@desc": "FullDocument"}) is True
    assert api.is_fulldocument({"@desc": "Drawing"}) is False

    amendment = {
        "@desc": "FullDocument",
        "ops:document-section": {"@name": "AMENDMENT"},
    }
    assert api.is_amendment_only(amendment) is True
    amendment["ops:document-section"] = [{"@name": "AMENDMENT"}, {"@name": "CLAIMS"}]
    assert api.is_amendment_only(amendment) is False
    assert api.is_amendment_only({"@desc": "Drawing"}) is False


def test_enrich_image_inquiry_info():
    info = {
        "FullDocument": {
            "@number-of-pages": "10",
            "ops:document-section": [{"@name": "DRAWINGS", "@start-page": "5"}],
        }
    }
    assert api.enrich_image_inquiry_info(info) is True
    assert info["META"] == {"drawing-start-page": 5, "drawing-total-count": 6}

    info = {
        "FullDocument": {
            "@number-of-pages": "10",
            "ops:document-section": [{"@name": "DRAWINGS", "@start-page": "5"}],
        },
        "Drawing": {"@number-of-pages": "3"},
    }
    api.enrich_image_inquiry_info(info)
    assert info["META"]["drawing-total-count"] == 3

    info = {}
    assert api.enrich_image_inquiry_info(info) is False
    assert info["META"] == {}


def test_image_representative_from_family(monkeypatch):
    class Family:
        def publications_by_country(self, exclude=None, countries=None):
            assert exclude == ["DE123A5"]
            return ["DE456A1", "WO789A1"]

    monkeypatch.setattr(api, "ops_family_members", lambda client, number: Family())
    patent = SmartMunch({"country": "DE", "number": "123", "kind": "A5"})

    assert api.image_representative_from_family("client", patent, ["DE", "WO"]) is True
    assert patent.country == "DE"
    assert patent.number == "456"
    assert patent.kind == "A1"


def test_image_representative(monkeypatch):
    representative = Mock(return_value="result")
    monkeypatch.setattr(api, "image_representative_from_family", representative)

    patent = SmartMunch({"country": "DE", "number": "123", "kind": "A5"})
    assert api.image_representative("client", patent) == "result"

    patent = SmartMunch({"country": "EP", "number": "123", "kind": "A4"})
    assert api.image_representative("client", patent) == "result"

    patent = SmartMunch({"country": "DE", "number": "123", "kind": "A1"})
    assert api.image_representative("client", patent) is None


def inquiry_payload(document):
    return {
        "ops:world-patent-data": {
            "ops:document-inquiry": {
                "ops:inquiry-result": [document],
            }
        }
    }


def inquiry_document(country, number, kind, nodes):
    return {
        "publication-reference": {
            "document-id": [
                {
                    "@document-id-type": "docdb",
                    "country": {"$": country},
                    "doc-number": {"$": number},
                    "kind": {"$": kind},
                },
                {
                    "@document-id-type": "epodoc",
                    "doc-number": {"$": country + number + kind},
                },
            ]
        },
        "ops:document-instance": nodes,
    }


def test_inquire_images(monkeypatch):
    client = fake_client()
    node = {
        "@desc": "FullDocument",
        "@link": "https://ops.example/full",
        "@number-of-pages": "10",
        "ops:document-section": [{"@name": "DRAWINGS", "@start-page": "5"}],
    }
    amendment = {
        "@desc": "FullDocument",
        "@link": "https://ops.example/amendment",
        "ops:document-section": [{"@name": "AMENDMENT"}],
    }
    response = fake_response(
        inquiry_payload(inquiry_document("DE", "123", "A1", [amendment, node]))
    )
    client._make_request = Mock(return_value=response)

    info = api.inquire_images.__wrapped__(client, "DE123A1")
    assert "FullDocument" in info
    assert info["META"]["drawing-start-page"] == 5
    assert client._make_request.call_args.args[1] == "DE.123.A1"


def test_inquire_images_epodoc_and_errors(monkeypatch):
    client = fake_client()
    node = {"@desc": "Drawing", "@link": "link", "@number-of-pages": "1"}
    client._make_request = Mock(
        return_value=fake_response(inquiry_payload(inquiry_document("DE", "123", "", [node])))
    )
    info = api.inquire_images.__wrapped__(client, "DE123")
    assert "Drawing" in info
    assert "epodoc" in client._make_request.call_args.args[0]

    with pytest.raises(HTTPException) as exc_info:
        api.inquire_images.__wrapped__(client, "")
    assert exc_info.value.status_code == 400

    client._make_request = Mock(return_value=fake_response(status=404, text="missing"))
    with pytest.raises(HTTPException) as exc_info:
        api.inquire_images.__wrapped__(client, "DE124A1")
    assert exc_info.value.status_code == 404

    client._make_request = Mock(return_value=fake_response(status=500, text="broken"))
    with pytest.raises(HTTPException) as exc_info:
        api.inquire_images.__wrapped__(client, "DE125A1")
    assert exc_info.value.status_code == 500

    bad_response = fake_response()
    bad_response.json = Mock(side_effect=JSONDecodeError("bad", "doc", 0))
    client._make_request = Mock(return_value=bad_response)
    with pytest.raises(HTTPException) as exc_info:
        api.inquire_images.__wrapped__(client, "DE126A1")
    assert exc_info.value.status_code == 500


def test_get_ops_image(monkeypatch):
    client = fake_client()
    monkeypatch.setattr(
        api,
        "inquire_images",
        lambda client, document: {
            "FullDocument": {"@link": "https://ops.example/full"},
            "META": {"drawing-start-page": 3},
        },
    )
    response = fake_response(content=b"image")
    client.image = Mock(return_value=response)
    measure = Mock()
    monkeypatch.setattr(api, "measure_response", measure)

    payload = api.get_ops_image(client, "DE1", 2, "FullDocumentDrawing", "pdf")
    assert payload == b"image"
    client.image.assert_called_once_with(
        "https://ops.example/full", range=4, document_format="application/pdf"
    )
    measure.assert_called_once_with(client, response)

    client.image = Mock(return_value=fake_response(status=404))
    with pytest.raises(HTTPException) as exc_info:
        api.get_ops_image(client, "DE1", 1, "FullDocument")
    assert exc_info.value.status_code == 404

    client.image = Mock(return_value=fake_response(status=500))
    error = HTTPException(500, "upstream")
    monkeypatch.setattr(api, "handle_error", lambda response, location: error)
    with pytest.raises(HTTPException):
        api.get_ops_image(client, "DE1", 1, "FullDocument")

    monkeypatch.setattr(api, "inquire_images", lambda client, document: None)
    with pytest.raises(HTTPException) as exc_info:
        api.get_ops_image(client, "DE1", 1, "FullDocument")
    assert exc_info.value.status_code == 404

    monkeypatch.setattr(
        api,
        "inquire_images",
        lambda client, document: {"Drawing": {"@link": "drawing", "@number-of-pages": "1"}},
    )
    with pytest.raises(HTTPException) as exc_info:
        api.get_ops_image(client, "DE1", 1, "FullDocument")
    assert exc_info.value.status_code == 404


def test_get_ops_image_japanese_abstract(monkeypatch):
    client = fake_client()
    monkeypatch.setattr(
        api,
        "inquire_images",
        lambda client, document: {
            "JapaneseAbstract": {"@link": "https://ops.example/japanese"},
            "META": {},
        },
    )
    client.image = Mock(return_value=fake_response(content=b"image"))
    monkeypatch.setattr(api, "measure_response", Mock())

    assert api.get_ops_image(client, "JP1", 2, "Drawing") == b"image"
    assert client.image.call_args.kwargs["range"] == 1


@pytest.mark.parametrize("page", [0, -1])
def test_get_ops_image_rejects_non_positive_page(monkeypatch, page):
    """Verify non-positive image page numbers return a structured 400 error."""
    client = fake_client()
    inquire = Mock()
    monkeypatch.setattr(api, "inquire_images", inquire)

    with pytest.raises(ServiceError) as exc_info:
        api.get_ops_image(client, "DE1", page, "FullDocument")

    assert exc_info.value.status_code == 400
    assert exc_info.value.errors == [
        {
            "location": "ops-image",
            "name": "page",
            "description": f"range must be a positive integer; got {page!r}",
        }
    ]
    inquire.assert_not_called()


def test_get_ops_image_translates_client_validation_error(monkeypatch):
    """Verify OPS client validation errors become structured 400 responses."""
    client = fake_client()
    monkeypatch.setattr(
        api,
        "inquire_images",
        lambda client, document: {"FullDocument": {"@link": "https://ops.example/full"}},
    )
    client.image = Mock(side_effect=InvalidRange("range must be a positive integer; got 0"))

    with pytest.raises(ServiceError) as exc_info:
        api.get_ops_image(client, "DE1", 1, "FullDocument")

    assert exc_info.value.status_code == 400
    assert exc_info.value.errors == [
        {
            "location": "ops-image",
            "name": "page",
            "description": "range must be a positive integer; got 0",
        }
    ]


def test_ops_description_and_claims(monkeypatch):
    client = fake_client()
    response = fake_response({"data": True})
    client._make_request = Mock(return_value=response)
    monkeypatch.setattr(api, "handle_response", lambda client, response, location: location)

    assert api.ops_description.__wrapped__(client, "EP666666") == "ops-description"
    assert api.ops_claims.__wrapped__(client, "EP666666", xml=True) == "ops-claims"
    assert client.accept_type == "application/json"


def test_ops_family_inpadoc(monkeypatch):
    client = fake_client()
    not_found = fake_response(status=404, text="missing")
    found = fake_response({"family": True})
    client.family = Mock(side_effect=[not_found, found])
    monkeypatch.setattr(api, "handle_response", lambda client, response, location: "family")

    assert api.ops_family_inpadoc.__wrapped__(client, "publication", "EP666666A1", "biblio") == "family"
    assert client.family.call_count == 2


def test_ops_family_inpadoc_empty_constituents(monkeypatch):
    """Verify empty family constituents are passed as an empty list."""
    client = fake_client()
    client.family = Mock(return_value=fake_response({"family": True}))
    monkeypatch.setattr(api, "handle_response", lambda client, response, location: "family")

    assert api.ops_family_inpadoc.__wrapped__(client, "publication", "EP666666A1", "") == "family"
    assert client.family.call_args.kwargs["constituents"] == []


def test_ops_family_inpadoc_comma_separated_constituents(monkeypatch):
    """Verify comma-separated family constituents are normalized into a list."""
    client = fake_client()
    client.family = Mock(return_value=fake_response({"family": True}))
    monkeypatch.setattr(api, "handle_response", lambda client, response, location: "family")

    assert api.ops_family_inpadoc.__wrapped__(client, "publication", "EP666666A1", "biblio,legal") == "family"
    assert client.family.call_args.kwargs["constituents"] == ["biblio", "legal"]


def test_ops_family_xml_and_register(monkeypatch):
    client = fake_client()
    client.family = Mock(return_value=fake_response({"family": True}))
    client.register = Mock(return_value=fake_response({"register": True}))
    monkeypatch.setattr(api, "handle_response", lambda client, response, location: location)

    assert api.ops_family_publication_docdb_xml(client, "publication", "EP1A1", "biblio") == "ops-family"
    assert client.accept_type == "application/json"

    assert api.ops_register.__wrapped__(client, "publication", "EP1A1") == "ops-register"
    assert client.register.call_args.kwargs["constituents"] == ["biblio"]

    api.ops_register.__wrapped__(client, "publication", "EP1A1", "biblio,events")
    assert client.register.call_args.kwargs["constituents"] == ["biblio", "events"]


def test_ops_family_xml_resets_accept_type_on_validation_error(monkeypatch):
    """Verify XML family validation failures reset the client format."""
    client = fake_client()
    client.family = Mock(side_effect=InvalidConstituent("invalid constituent"))
    handle_response = Mock()
    monkeypatch.setattr(api, "handle_response", handle_response)

    with pytest.raises(InvalidConstituent):
        api.ops_family_publication_docdb_xml(client, "publication", "EP1A1", "bogus")

    assert client.accept_type == "application/json"
    handle_response.assert_not_called()


def test_pdf_document_build(monkeypatch):
    client = fake_client()
    monkeypatch.setattr(
        api,
        "inquire_images",
        lambda client, patent: {
            "FullDocument": {
                "@number-of-pages": "2",
                "ops:document-section": [{"@name": "DRAWINGS"}],
            }
        },
    )
    monkeypatch.setattr(api, "get_ops_image_pdf", lambda client, patent, page: "page{}".format(page).encode())
    monkeypatch.setattr(api, "pdf_join", lambda pages: b"".join(pages))
    monkeypatch.setattr(api, "pdf_make_metadata", lambda *args: "metadata")
    monkeypatch.setattr(api, "pdf_set_metadata", lambda document, metadata: document + b"-meta")

    assert api.pdf_document_build.__wrapped__(client, "EP1") == b"page1page2-meta"

    monkeypatch.setattr(api, "inquire_images", lambda client, patent: None)
    with pytest.raises(HTTPException):
        api.pdf_document_build.__wrapped__(client, "EP2")

    monkeypatch.setattr(api, "inquire_images", lambda client, patent: {"Drawing": {}})
    with pytest.raises(HTTPException):
        api.pdf_document_build.__wrapped__(client, "EP3")


def test_biblio_helpers(monkeypatch):
    monkeypatch.setattr(
        api,
        "get_ops_biblio_data",
        lambda client, reference_type, patent: {
            "ops:world-patent-data": {
                "exchange-documents": {"exchange-document": [{"@kind": "A1"}]}
            }
        },
    )
    assert api.ops_biblio_documents("client", "EP1") == [{"@kind": "A1"}]

    assert api.ops_document_kindcodes.__wrapped__("client", "EP1") == ["A1"]

    monkeypatch.setattr(
        api,
        "ops_biblio_documents",
        lambda client, patent: [{"@status": "not found"}],
    )
    with pytest.raises(HTTPException):
        api.ops_document_kindcodes.__wrapped__("client", "EP1")


def test_get_ops_biblio_data(monkeypatch):
    client = fake_client()
    client.published_data = Mock(return_value=fake_response({"ok": True}))
    monkeypatch.setattr(api, "handle_response", lambda client, response, location: "biblio")

    assert api.get_ops_biblio_data.__wrapped__(client, "publication", "EP1A1") == "biblio"
    assert api.get_ops_biblio_data.__wrapped__(client, "publication", "EP1") == "biblio"


def test_get_document_number_date():
    docref = [
        {
            "@document-id-type": "epodoc",
            "doc-number": {"$": "EP1A1"},
            "date": {"$": "20200101"},
        },
        {
            "@document-id-type": "docdb",
            "country": {"$": "EP"},
            "doc-number": {"$": "1"},
            "kind": {"$": "A1"},
        },
    ]
    assert api._get_document_number_date(docref, "epodoc") == ("EP1A1", "20200101")
    assert api._get_document_number_date(docref, "docdb") == ("EP1A1", None)
    assert api._get_document_number_date(docref, "unknown") == (None, None)


def test_ops_family_members_and_collection(monkeypatch):
    family_response = {
        "ops:world-patent-data": {
            "ops:patent-family": {
                "ops:family-member": [
                    {
                        "publication-reference": {
                            "document-id": [
                                {
                                    "@document-id-type": "docdb",
                                    "country": {"$": "DE"},
                                    "doc-number": {"$": "1"},
                                    "kind": {"$": "A1"},
                                },
                                {
                                    "@document-id-type": "epodoc",
                                    "doc-number": {"$": "DE1A1"},
                                },
                            ]
                        },
                        "application-reference": {
                            "document-id": [
                                {
                                    "@document-id-type": "docdb",
                                    "country": {"$": "DE"},
                                    "doc-number": {"$": "2"},
                                    "kind": {"$": "A1"},
                                }
                            ]
                        },
                    }
                ]
            }
        }
    }
    monkeypatch.setattr(api, "ops_family_inpadoc", lambda *args, **kwargs: family_response)

    family = api.ops_family_members("client", "DE1A1")
    assert len(family.items) == 1
    assert family.items[0]["publication"]["number-docdb"] == "DE1A1"
    assert family.items[0]["application"]["number-docdb"] == "DE2A1"
    assert "OPSFamilyMembers" in repr(family)
    assert family.publications_by_country(countries=["DE"]) == ["DE1A1"]
    assert family.publications_by_country(exclude=["DE1A1"], countries=["DE"]) == []


def test_format_helpers():
    assert list(api._flatten_ops_json_list([{"$": "a"}, {"$": "b"}])) == ["a", "b"]
    assert api._format_title({"@lang": "en", "$": "Title"}) == "[EN] Title"
    assert api._format_title({"$": "Title"}) == "[] Title"
    assert api._format_abstract({"@lang": "de", "p": [{"$": "one"}, {"$": "two"}]}) == "[DE] one\ntwo"
    assert api._format_abstract(None) is None

    parties = [
        {
            "@sequence": "2",
            "@data-format": "epodoc",
            "applicant-name": {"name": {"$": "Second"}},
        },
        {
            "@sequence": "2",
            "@data-format": "original",
            "applicant-name": {"name": {"$": "Second Original"}},
        },
        {
            "@sequence": "1",
            "@data-format": "original",
            "applicant-name": {"name": {"$": "First Original"}},
        },
        {
            "@sequence": "1",
            "@data-format": "epodoc",
            "applicant-name": {"name": {"$": "First\u2002Epodoc"}},
        },
    ]
    assert api._mogrify_parties(parties, "applicant-name") == [
        "First Epodoc; First Original",
        "Second; Second Original",
    ]


def test_result_list_compact():
    exchange_document = {
        "bibliographic-data": {
            "application-reference": {
                "document-id": [
                    {
                        "@document-id-type": "epodoc",
                        "doc-number": {"$": "EP1"},
                        "date": {"$": "20200102"},
                    }
                ]
            },
            "publication-reference": {
                "document-id": [
                    {
                        "@document-id-type": "epodoc",
                        "doc-number": {"$": "EP2"},
                        "date": {"$": "20200203"},
                    }
                ]
            },
            "invention-title": [{"@lang": "en", "$": "Title"}],
            "parties": {
                "applicants": {
                    "applicant": [
                        {
                            "@sequence": "1",
                            "@data-format": "epodoc",
                            "applicant-name": {"name": {"$": "ACME"}},
                        },
                        {
                            "@sequence": "1",
                            "@data-format": "original",
                            "applicant-name": {"name": {"$": "ACME Original"}},
                        },
                    ]
                },
                "inventors": {
                    "inventor": [
                        {
                            "@sequence": "1",
                            "@data-format": "epodoc",
                            "inventor-name": {"name": {"$": "Jane"}},
                        },
                        {
                            "@sequence": "1",
                            "@data-format": "original",
                            "inventor-name": {"name": {"$": "Jane Original"}},
                        },
                    ]
                },
            },
        },
        "abstract": {"@lang": "en", "p": [{"$": "line1"}, {"$": "line2"}]},
    }
    response = {
        "ops:world-patent-data": {
            "ops:biblio-search": {
                "ops:search-result": {
                    "exchange-documents": [{"exchange-document": exchange_document}]
                }
            }
        }
    }

    items = api._result_list_compact(response)
    assert items[0]["pubnumber"] == "EP2"
    assert items[0]["pubdate"] == "2020-02-03"
    assert items[0]["appdate"] == "2020-01-02"
    assert items[0]["title"] == ["[EN] Title"]
    assert items[0]["abstract"] == ["[EN] line1\nline2"]
    assert items[0]["applicant"] == ["ACME; ACME Original"]
    assert items[0]["inventor"] == ["Jane; Jane Original"]

    minimal = {
        "ops:world-patent-data": {
            "ops:biblio-search": {
                "ops:search-result": {
                    "exchange-documents": [
                        {
                            "exchange-document": {
                                "bibliographic-data": {
                                    "application-reference": {"document-id": []},
                                    "publication-reference": {"document-id": []},
                                }
                            }
                        }
                    ]
                }
            }
        }
    }
    items = api._result_list_compact(minimal)
    assert items[0]["title"] is None
    assert items[0]["abstract"] is None
    assert items[0]["applicant"] is None
    assert items[0]["inventor"] is None


def test_summarize_metrics_and_usage():
    payload = {
        "environments": [
            {
                "dimensions": [
                    {
                        "metrics": [
                            {"name": "total_response_size", "values": [{"value": "1.5"}, {"value": "2"}]},
                            {"name": "message_count", "values": [{"value": "3"}]},
                        ]
                    }
                ]
            }
        ]
    }
    assert api._summarize_metrics(payload, "total_response_size") == 3.5
    assert api._summarize_metrics(payload, "message_count") == 3.0
    assert api._summarize_metrics({}, "message_count") == "error while computing value"

    client = fake_client()
    client.key = "consumer-key"
    client._make_request = Mock(return_value=fake_response(payload))

    result = api.ops_service_usage(client, "01/01/2024", "02/01/2024")
    assert result == {
        "time-range": "01/01/2024 to 02/01/2024",
        "response-size": 3.5,
        "message-count": 3.0,
    }


def test_analytics_family(monkeypatch):
    empty_response = {
        "ops:world-patent-data": {
            "ops:biblio-search": {
                "ops:search-result": {"exchange-documents": []}
            }
        }
    }
    monkeypatch.setattr(api, "ops_published_data_search", lambda *args: empty_response)
    assert api.analytics_family("client", "q") == {}

    response = {
        "ops:world-patent-data": {
            "ops:biblio-search": {
                "ops:search-result": {
                    "exchange-documents": [
                        {
                            "exchange-document": {
                                "@family-id": "fam1",
                                "bibliographic-data": {
                                    "publication-reference": {
                                        "document-id": [
                                            {
                                                "@document-id-type": "epodoc",
                                                "doc-number": {"$": "EP1A1"},
                                            }
                                        ]
                                    }
                                },
                            }
                        }
                    ]
                }
            }
        }
    }
    monkeypatch.setattr(api, "ops_published_data_search", lambda *args: response)
    monkeypatch.setattr(api, "ops_family_members", Mock(side_effect=RuntimeError("missing")))
    assert api.analytics_family("client", "q") == {"fam1": {}}


def test_ops_published_data_search_swap_family(monkeypatch):
    results = {"results": True}
    swapped = SimpleNamespace(swapped=True)
    monkeypatch.setattr(api, "ops_published_data_search", Mock(return_value=results))
    swap = Mock(return_value=swapped)
    monkeypatch.setattr(api, "results_swap_family_members", swap)

    assert api.ops_published_data_search_swap_family.__wrapped__(
        "client", "biblio", "q", "1-10"
    ) is swapped
    swap.assert_called_once_with("client", results)


def test_ops_published_data_search_wrapper(monkeypatch):
    monkeypatch.setattr(api, "ops_published_data_search_real", Mock(return_value="result"))
    assert api.ops_published_data_search.__wrapped__("client", "biblio", "q", "1-10") == "result"


def test_results_swap_family_members_biblio_error(monkeypatch):
    response = {
        "ops:world-patent-data": {
            "ops:biblio-search": {
                "ops:search-result": {
                    "exchange-documents": [
                        {"exchange-document": [exchange_document("FR", "111", "A1", "fam1")]}
                    ]
                }
            }
        }
    }
    family = SimpleNamespace(
        items=[
            {"publication": {"number-docdb": "DE1A1"}},
            {"publication": {"number-docdb": "DE2A1"}},
        ]
    )
    monkeypatch.setattr(api, "ops_family_members", lambda client, number: family)
    monkeypatch.setattr(
        api,
        "ops_biblio_documents",
        Mock(
            side_effect=[
                RuntimeError("missing"),
                [exchange_document("DE", "2", "A1", "fam1")],
            ]
        ),
    )

    result = api.results_swap_family_members("client", response)
    assert result.selected_numbers == ["DE2A1"]


def test_image_representative_from_family_filter_and_empty(monkeypatch):
    class Family:
        def __init__(self, alternatives):
            self.alternatives = alternatives

        def publications_by_country(self, exclude=None, countries=None):
            return self.alternatives

    monkeypatch.setattr(
        api, "ops_family_members", lambda client, number: Family(["DE1A1", "WO1A1"])
    )
    patent = SmartMunch({"country": "DE", "number": "123", "kind": "A5"})

    assert api.image_representative_from_family(
        "client", patent, ["DE", "WO"], func_filter=lambda item: item.startswith("WO")
    ) is True
    assert patent.country == "WO"
    assert patent.number == "1"

    monkeypatch.setattr(api, "ops_family_members", lambda client, number: Family([]))
    patent = SmartMunch({"country": "DE", "number": "123", "kind": "A5"})
    assert api.image_representative_from_family("client", patent, ["DE", "WO"]) is False


def test_image_representative_kindcode_filter(monkeypatch):
    def representative(client, patent, countries, func_filter=None):
        assert func_filter is not None
        assert func_filter("DE1A5") is False
        assert func_filter("DE1A8") is False
        assert func_filter("DE1A1") is True
        return "representative"

    monkeypatch.setattr(api, "image_representative_from_family", representative)
    patent = SmartMunch({"country": "DE", "number": "123", "kind": "A5"})
    assert api.image_representative("client", patent) == "representative"


def test_get_ops_image_pdf(monkeypatch):
    get_ops_image = Mock(return_value=b"pdf")
    monkeypatch.setattr(api, "get_ops_image", get_ops_image)
    assert api.get_ops_image_pdf.__wrapped__("client", "EP1", 2) == b"pdf"
    get_ops_image.assert_called_once_with("client", "EP1", 2, "FullDocument", "pdf")


@pytest.mark.parametrize(
    "status_code,text,expected",
    [
        (500, "SERVER.DomainAccess", "maintenance mode"),
        (404, "CLIENT.InvalidCountryCode", "InvalidCountryCode"),
        (404, "SERVER.NoExtendedFamily", "NoExtendedFamily"),
    ],
)
def test_handle_error_special_cases(status_code, text, expected):
    response = SimpleNamespace(
        status_code=status_code,
        reason="Error",
        text=text,
        headers={"content-type": "text/xml"},
        content=text.encode(),
        url="https://ops.example/resource",
    )

    error = api.handle_error(response, "ops-search")
    assert expected in error.errors[0]["description"]["text"]


def test_analytics_family_enrichment(monkeypatch):
    response = {
        "ops:world-patent-data": {
            "ops:biblio-search": {
                "ops:search-result": {
                    "exchange-documents": [
                        {
                            "exchange-document": {
                                "@family-id": "fam1",
                                "bibliographic-data": {
                                    "publication-reference": {
                                        "document-id": [
                                            {
                                                "@document-id-type": "epodoc",
                                                "doc-number": {"$": "EP1A1"},
                                            }
                                        ]
                                    }
                                },
                            }
                        }
                    ]
                }
            }
        }
    }
    family_member = {
        "publication": {
            "number-docdb": "EP1A1",
            "number-epodoc": "EP1A1",
        }
    }
    family = SimpleNamespace(
        items=[family_member],
        raw=[
            {
                "priority-claim": {
                    "priority-active-indicator": {"$": "YES"},
                    "document-id": [
                        {
                            "@document-id-type": "docdb",
                            "country": {"$": "DE"},
                            "doc-number": {"$": "1"},
                            "kind": {"$": "A1"},
                            "date": {"$": "20110101"},
                        }
                    ],
                }
            }
        ],
    )
    claims_response = {
        "ops:world-patent-data": {
            "ftxt:fulltext-documents": {
                "ftxt:fulltext-document": {
                    "claims": {
                        "@lang": "en",
                        "claim": {
                            "claim-text": [
                                {"$": "one two"},
                                {"$": "three"},
                            ]
                        },
                    }
                }
            }
        }
    }
    description_response = {
        "ops:world-patent-data": {
            "ftxt:fulltext-documents": {
                "ftxt:fulltext-document": {
                    "description": {
                        "@lang": "en",
                        "p": [{"$": "four five"}, {"$": "six"}],
                    }
                }
            }
        }
    }
    register_response = {
        "ops:world-patent-data": {
            "ops:register-search": {
                "reg:register-documents": {
                    "reg:register-document": {
                        "reg:bibliographic-data": {
                            "reg:designation-of-states": [
                                {
                                    "@change-gazette-num": "1",
                                    "reg:designation-pct": {
                                        "reg:regional": {
                                            "reg:region": {
                                                "reg:country": {"$": "EP"},
                                            },
                                            "reg:country": [{"$": "DE"}, {"$": "FR"}],
                                        }
                                    },
                                }
                            ]
                        }
                    }
                }
            }
        }
    }

    monkeypatch.setattr(api, "ops_published_data_search", lambda *args: response)
    monkeypatch.setattr(api, "ops_family_members", lambda client, number: family)
    monkeypatch.setattr(api, "ops_claims", lambda client, number: claims_response)
    monkeypatch.setattr(api, "ops_description", lambda client, number: description_response)
    monkeypatch.setattr(
        api,
        "inquire_images",
        lambda client, number: {"META": {"drawing-total-count": 2}},
    )
    monkeypatch.setattr(api, "ops_register", lambda *args: register_response)

    payload = api.analytics_family("client", "q")
    assert payload["fam1"]["family-members"] == [family_member]
    assert payload["fam1"]["priority-claim"] == {
        "number-docdb": "DE1A1",
        "date": "20110101",
    }
    assert family_member["statistics"] == {
        "claims-language": "en",
        "claims-words-first": 2,
        "claims-words-total": 3,
        "claims-count": 2,
        "description-words-total": 3,
        "drawings-count": 2,
    }
    assert family_member["register"]["designated-states"] == {
        "gazette-num": "1",
        "region": "EP",
        "countries": ["DE", "FR"],
    }


def test_analytics_family_enrichment_errors(monkeypatch):
    response = {
        "ops:world-patent-data": {
            "ops:biblio-search": {
                "ops:search-result": {
                    "exchange-documents": [
                        {
                            "exchange-document": {
                                "@family-id": "fam1",
                                "bibliographic-data": {
                                    "publication-reference": {
                                        "document-id": [
                                            {
                                                "@document-id-type": "epodoc",
                                                "doc-number": {"$": "EP1A1"},
                                            }
                                        ]
                                    }
                                },
                            }
                        }
                    ]
                }
            }
        }
    }
    family_member_one = {
        "publication": {"number-docdb": "EP1A1", "number-epodoc": "EP1A1"}
    }
    family_member_two = {
        "publication": {"number-docdb": "EP2A1", "number-epodoc": "EP2A1"}
    }
    family = SimpleNamespace(
        items=[family_member_one, family_member_two],
        raw=[{"priority-claim": {}}],
    )
    claims_response = {
        "ops:world-patent-data": {
            "ftxt:fulltext-documents": {
                "ftxt:fulltext-document": {
                    "claims": {
                        "@lang": "en",
                        "claim": {"claim-text": [{"$": "one two"}]},
                    }
                }
            }
        }
    }
    description_response = {
        "ops:world-patent-data": {
            "ftxt:fulltext-documents": {
                "ftxt:fulltext-document": {
                    "description": {"@lang": "en", "p": [{"$": "four five"}]}
                }
            }
        }
    }
    malformed_register_response = {
        "ops:world-patent-data": {
            "ops:register-search": {
                "reg:register-documents": {
                    "reg:register-document": {
                        "reg:bibliographic-data": {
                            "reg:designation-of-states": [{"@change-gazette-num": "1"}]
                        }
                    }
                }
            }
        }
    }

    monkeypatch.setattr(api, "ops_published_data_search", lambda *args: response)
    monkeypatch.setattr(api, "ops_family_members", lambda client, number: family)
    monkeypatch.setattr(
        api,
        "ops_claims",
        Mock(
            side_effect=lambda client, number: (
                RuntimeError("missing") if number == "EP1A1" else claims_response
            )
        ),
    )
    monkeypatch.setattr(
        api,
        "ops_description",
        Mock(
            side_effect=lambda client, number: (
                RuntimeError("missing") if number == "EP1A1" else description_response
            )
        ),
    )
    monkeypatch.setattr(
        api,
        "inquire_images",
        Mock(side_effect=RuntimeError("missing")),
    )
    monkeypatch.setattr(
        api,
        "ops_register",
        Mock(side_effect=[RuntimeError("missing"), malformed_register_response]),
    )

    payload = api.analytics_family("client", "q")
    assert "statistics" not in family_member_one
    assert family_member_two["statistics"] == {
        "claims-language": "en",
        "claims-words-first": 2,
        "claims-words-total": 2,
        "claims-count": 1,
        "description-words-total": 2,
    }
    assert "register" not in family_member_two
    assert payload["fam1"]["family-members"] == [family_member_one, family_member_two]
