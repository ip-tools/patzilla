# -*- coding: utf-8 -*-
from datetime import date
from types import SimpleNamespace

import pytest

from patzilla.access.generic.exceptions import NoResultsException, SearchException
from patzilla.access.uspto.expression import USPTOExpression, USPTOSearchParser, expand_field_aliases
from patzilla.access.uspto.opendata import (
    UsptoOpendataClient,
    UsptoOpendataClientPool,
    UsptoOpendataCredentialsGetter,
    UsptoOpendataNotConfigured,
    UsptoOpendataSearchResponse,
    create_pool,
    document_to_publication_number,
    uspto_opendata_search,
    wrapper_to_document,
)
from patzilla.util.data.container import SmartMunch


def make_meta(**overrides):
    """Build application metadata for tests."""
    data = {
        "patent_number": "11646472",
        "earliest_publication_number": "20210138233",
        "invention_title": "Solar-powered widget",
        "application_status_description_text": "Patented Case",
        "application_status_date": date(2023, 1, 1),
        "filing_date": date(2019, 1, 1),
        "effective_filing_date": date(2019, 1, 1),
        "grant_date": date(2023, 1, 1),
        "earliest_publication_date": date(2021, 1, 1),
        "application_type_label_name": "Utility",
        "inventor_bag": [
            SimpleNamespace(
                inventor_name_text="Jane Doe",
                first_name="Jane",
                middle_name=None,
                last_name="Doe",
                name_prefix=None,
                name_suffix=None,
            )
        ],
        "applicant_bag": [
            SimpleNamespace(
                applicant_name_text="ACME Corporation",
                first_name=None,
                middle_name=None,
                last_name=None,
                name_prefix=None,
                name_suffix=None,
            )
        ],
        "cpc_classification_bag": ["G06F 1/00"],
        "uspc_symbol_text": "713/1",
        "examiner_name_text": "John Examiner",
        "group_art_unit_number": "2100",
    }
    data.update(overrides)
    return SimpleNamespace(**data)


def make_wrapper(**overrides):
    """Build a patent file wrapper for tests."""
    data = {
        "application_number_text": "18045436",
        "application_meta_data": make_meta(),
        "assignment_bag": [],
    }
    data.update(overrides)
    return SimpleNamespace(**data)


def make_response(wrappers=None, count=None):
    """Build an ODP search response for tests."""
    wrappers = wrappers or [make_wrapper()]
    return SimpleNamespace(
        count=count if count is not None else len(wrappers),
        patent_file_wrapper_data_bag=wrappers,
        request_identifier="request-123",
    )


class FakePatentDataClient:
    """Minimal stand-in for pyUSPTO's PatentDataClient."""
    def __init__(self, response=None, metadata=None, error=None):
        """Initialize the test double."""
        self.response = response or make_response()
        self.metadata = metadata
        self.error = error
        self.search_calls = []
        self.metadata_calls = []

    def search_applications(self, **kwargs):
        """Record and return a canned search response."""
        self.search_calls.append(kwargs)
        if self.error:
            raise self.error
        return self.response

    def get_IFW_metadata(self, **kwargs):
        """Record and return canned file wrapper metadata."""
        self.metadata_calls.append(kwargs)
        if callable(self.metadata):
            return self.metadata(**kwargs)
        return self.metadata


def test_wrapper_to_document_projects_bibliographic_data():
    """Test wrapper to document projects bibliographic data."""
    document = wrapper_to_document(make_wrapper())

    assert document["application_number"] == "18045436"
    assert document["patent_number"] == "11646472"
    assert document["earliest_publication_number"] == "20210138233"
    assert document["title"] == "Solar-powered widget"
    assert document["inventors"] == ["Jane Doe"]
    assert document["applicants"] == ["ACME Corporation"]
    assert document["cpc_classifications"] == ["G06F 1/00"]
    assert document["url"] == "https://data.uspto.gov/patent-file-wrapper/18045436"


def test_wrapper_to_document_handles_missing_metadata():
    """Test wrapper to document handles missing metadata."""
    document = wrapper_to_document(SimpleNamespace(application_number_text="123", application_meta_data=None))
    assert document["application_number"] == "123"
    assert document["patent_number"] is None
    assert document["inventors"] == []


def test_document_to_publication_number_prefers_publication():
    """Test document to publication number prefers publication."""
    assert document_to_publication_number({"earliest_publication_number": "20210138233"}) == "US20210138233"
    assert document_to_publication_number({"patent_number": "11646472"}) == "US11646472"
    assert document_to_publication_number({}) is None


def test_search_response_maps_odp_response():
    """Test search response maps odp response."""
    response = UsptoOpendataSearchResponse(
        make_response(),
        SmartMunch({"offset": 0, "limit": 25, "max_hits": 42}),
    )
    result = response.render()

    assert result.meta.upstream.name == "uspto"
    assert result.meta.upstream.count == 1
    assert result.meta.upstream.request_identifier == "request-123"
    assert result.meta.navigator.count_total == 1
    assert result.meta.navigator.count_page == 1
    assert result.meta.navigator.offset == 0
    assert result.meta.navigator.limit == 25
    assert result.meta.navigator.max_hits == 42
    # The base response normalizes publication numbers for OPS.
    assert result.numbers == ["US2021138233"]
    assert result.details[0]["upstream_provider"] == "uspto"


def test_search_response_maps_pyuspto_model():
    """Test search response maps pyuspto model."""
    pytest.importorskip("pyUSPTO")
    from pyUSPTO.models.patent_data import PatentDataResponse

    payload = {
        "count": 1,
        "patentFileWrapperDataBag": [{
            "applicationNumberText": "18045436",
            "applicationMetaData": {
                "inventionTitle": "Test",
                "patentNumber": "11646472",
                "earliestPublicationNumber": "20210138233",
                "filingDate": "2019-01-01",
                "grantDate": "2023-01-01",
                "earliestPublicationDate": "2021-01-01",
                "applicationStatusDescriptionText": "Patented Case",
                "inventorBag": [{"inventorNameText": "Jane Doe"}],
                "applicantBag": [{"applicantNameText": "ACME"}],
                "cpcClassificationBag": ["G06F 1/00"],
            },
        }],
    }
    response = PatentDataResponse.from_dict(payload)
    result = UsptoOpendataSearchResponse(response, {"offset": 0, "limit": 25}).render()

    assert result.numbers == ["US2021138233"]
    assert result.details[0]["inventors"] == ["Jane Doe"]
    assert result.details[0]["applicants"] == ["ACME"]


def test_search_response_handles_application_without_publication():
    """Test search response handles application without publication."""
    wrapper = make_wrapper(application_meta_data=make_meta(
        patent_number=None,
        earliest_publication_number=None,
    ))
    response = UsptoOpendataSearchResponse(make_response([wrapper]), {"offset": 0, "limit": 25})
    result = response.render()
    assert result.details[0]["publication_number"] is None


def test_client_search_passes_expression_and_paging():
    """Test client search passes expression and paging."""
    fake = FakePatentDataClient()
    client = UsptoOpendataClient(client=fake)

    result = client.search_real(
        SmartMunch({"expression": "applicationMetaData.applicationNumberText:18045436"}),
        SmartMunch({"offset": 10, "limit": 50}),
    )

    assert fake.search_calls == [{
        "query": "applicationMetaData.applicationNumberText:18045436",
        "sort": None,
        "offset": 10,
        "limit": 50,
    }]
    assert result.meta.navigator.count_total == 1


def test_client_search_clamps_page_size():
    """Test client search clamps page size."""
    fake = FakePatentDataClient()
    client = UsptoOpendataClient(client=fake)
    client.search_real(SmartMunch({"expression": "test"}), SmartMunch({"limit": 9999}))
    assert fake.search_calls[0]["limit"] == client.pagesize


def test_client_search_returns_empty_result_on_not_found():
    """Test client search returns empty result on not found."""
    class NotFoundException(Exception):
        """Exception used to simulate a missing document."""
        pass

    fake = FakePatentDataClient(error=NotFoundException("not found"))
    client = UsptoOpendataClient(client=fake)
    result = client.search_real(SmartMunch({"expression": "test"}), SmartMunch())
    assert result.meta.navigator.count_total == 0
    assert result.numbers == []


def test_client_search_reports_upstream_error():
    """Test client search reports upstream error."""
    fake = FakePatentDataClient(error=RuntimeError("kaputt"))
    client = UsptoOpendataClient(client=fake)
    with pytest.raises(SearchException) as ex:
        client.search_real(SmartMunch({"expression": "test"}), SmartMunch())
    assert "RuntimeError: kaputt" in str(ex.value)


def test_client_requires_api_key(monkeypatch):
    """Test client requires api key."""
    monkeypatch.delenv("USPTO_API_KEY", raising=False)
    client = UsptoOpendataClient(api_key=None)
    with pytest.raises(UsptoOpendataNotConfigured):
        client.client

    with pytest.raises(UsptoOpendataNotConfigured):
        client.search_real(SmartMunch({"expression": "test"}), SmartMunch())


def test_client_accepts_environment_api_key(monkeypatch):
    """Test client accepts environment api key."""
    monkeypatch.setenv("USPTO_API_KEY", "test-key")
    client = UsptoOpendataClient()
    assert client.api_key == "test-key"


def test_client_builds_pyuspto_client():
    """Test client builds pyuspto client."""
    pytest.importorskip("pyUSPTO")
    client = UsptoOpendataClient(api_key="test-key")
    try:
        assert client.client is not None
    finally:
        client.close()


def test_client_lookup_publication():
    """Test client lookup publication."""
    fake = FakePatentDataClient(metadata=make_wrapper())
    client = UsptoOpendataClient(client=fake)

    document = client.get_document("US20210138233")

    assert document["application_number"] == "18045436"
    assert fake.metadata_calls == [{"publication_number": "20210138233"}]


def test_client_lookup_patent():
    """Test client lookup patent."""
    fake = FakePatentDataClient(metadata=make_wrapper())
    client = UsptoOpendataClient(client=fake)
    client.get_document("US11646472")
    assert fake.metadata_calls == [{"patent_number": "11646472"}]


def test_client_lookup_application_falls_back():
    """Test client lookup application falls back."""
    def resolve(**kwargs):
        """Resolve a canned metadata response."""
        if "patent_number" in kwargs:
            return None
        return make_wrapper()

    fake = FakePatentDataClient(metadata=resolve)
    client = UsptoOpendataClient(client=fake)
    document = client.get_document("18045436")

    assert document["application_number"] == "18045436"
    assert fake.metadata_calls == [
        {"patent_number": "18045436"},
        {"application_number": "18045436"},
    ]


def test_client_lookup_returns_none_for_unknown_document():
    """Test client lookup returns none for unknown document."""
    class NotFoundException(Exception):
        """Exception used to simulate a missing document."""
        pass

    def resolve(**kwargs):
        """Resolve a canned metadata response."""
        raise NotFoundException("not found")

    fake = FakePatentDataClient(metadata=resolve)
    client = UsptoOpendataClient(client=fake)
    assert client.get_document("18045436") is None


def test_client_lookup_rejects_foreign_document():
    """Test client lookup rejects foreign document."""
    client = UsptoOpendataClient(client=FakePatentDataClient())
    with pytest.raises(ValueError, match="only supports US documents"):
        client.get_document("EP1234567")


def test_search_helper_signals_no_results():
    """Test search helper signals no results."""
    fake = FakePatentDataClient(response=make_response(wrappers=[], count=0))
    client = UsptoOpendataClient(client=fake)
    with pytest.raises(NoResultsException):
        uspto_opendata_search(client, SmartMunch({"expression": "test"}), SmartMunch())


def test_credentials_from_settings():
    """Test credentials from settings."""
    settings = SmartMunch({"datasource": SmartMunch({"uspto": SmartMunch({"api_key": "test-key"})})})
    assert UsptoOpendataCredentialsGetter.from_settings(settings) == {"api_key": "test-key"}


def test_credentials_from_settings_missing_key():
    """Test credentials from settings missing key."""
    settings = SmartMunch({"datasource": SmartMunch({"uspto": SmartMunch()})})
    with pytest.raises(KeyError):
        UsptoOpendataCredentialsGetter.from_settings(settings)


def test_credentials_from_environment(monkeypatch):
    """Test credentials from environment."""
    monkeypatch.setenv("USPTO_API_KEY", "test-key")
    assert UsptoOpendataCredentialsGetter.from_environment() == {"api_key": "test-key"}


def test_credentials_from_environment_missing_key(monkeypatch):
    """Test credentials from environment missing key."""
    monkeypatch.delenv("USPTO_API_KEY", raising=False)
    with pytest.raises(KeyError):
        UsptoOpendataCredentialsGetter.from_environment()


def test_create_pool_without_api_key(monkeypatch):
    """Test create pool without api key."""
    monkeypatch.delenv("USPTO_API_KEY", raising=False)
    settings = SmartMunch({"datasource": SmartMunch({"uspto": SmartMunch()})})
    pool = create_pool(settings)
    assert isinstance(pool, UsptoOpendataClientPool)
    assert pool.api_key is None


def test_create_pool_from_environment(monkeypatch):
    """Test create pool from environment."""
    monkeypatch.setenv("USPTO_API_KEY", "test-key")
    settings = SmartMunch({"datasource": SmartMunch({"uspto": SmartMunch()})})
    pool = create_pool(settings)
    assert isinstance(pool, UsptoOpendataClientPool)
    assert pool.api_key == "test-key"


def test_pool_requires_credentials():
    """Test pool requires credentials."""
    pool = UsptoOpendataClientPool()
    with pytest.raises(Exception):
        pool.get("system")


def test_resolve_client_uses_user_credentials(monkeypatch):
    """Test resolve client uses user credentials."""
    from patzilla.access import resolve_client

    monkeypatch.delenv("USPTO_API_KEY", raising=False)
    pool = UsptoOpendataClientPool()
    settings = SmartMunch({"datasource": SmartMunch({"uspto": SmartMunch()})})
    user = SimpleNamespace(
        userid="jane",
        upstream_credentials={"uspto": {"api_key": "user-key"}},
    )

    client = resolve_client({"uspto": pool}, "uspto", settings, user=user)

    assert client is not None
    assert client.api_key == "user-key"


def test_expression_patent_number_publication():
    """Test expression patent number publication."""
    expression = USPTOExpression.pair_to_lucene("patentnumber", "US20210138233")
    assert "applicationMetaData.earliestPublicationNumber:20210138233" in expression["query"]


def test_expression_patent_number_ambiguous():
    """Test expression patent number ambiguous."""
    expression = USPTOExpression.pair_to_lucene("patentnumber", "US11646472")
    assert "applicationMetaData.patentNumber:11646472" in expression["query"]
    assert "applicationMetaData.applicationNumberText:11646472" in expression["query"]

    expression = USPTOExpression.pair_to_lucene("patentnumber", "11646472")
    assert "applicationMetaData.patentNumber:11646472" in expression["query"]


def test_expression_fulltext():
    """Test expression fulltext."""
    expression = USPTOExpression.pair_to_lucene("fulltext", "solar energy")
    assert "applicationMetaData.inventionTitle" in expression["query"]
    assert '"solar energy"' in expression["query"]


def test_expression_dates():
    """Test expression dates."""
    assert USPTOExpression.pair_to_lucene("appdate", "2020")["query"] == (
        "applicationMetaData.filingDate:[2020-01-01 TO 2020-12-31]"
    )
    assert USPTOExpression.pair_to_lucene("appdate", "2019-2020")["query"] == (
        "applicationMetaData.filingDate:[2019-01-01 TO 2020-12-31]"
    )


def test_expression_country():
    """Test expression country."""
    assert USPTOExpression.pair_to_lucene("country", "US")["query"] == (
        "applicationMetaData.applicationNumberText:*"
    )
    assert "error" in USPTOExpression.pair_to_lucene("country", "EP")


def test_expression_unknown_field():
    """Test expression unknown field."""
    assert "error" in USPTOExpression.pair_to_lucene("foo", "bar")


def test_expand_field_aliases():
    """Test expand field aliases."""
    assert expand_field_aliases("patentNumber:11646472") == (
        "applicationMetaData.patentNumber:11646472"
    )
    assert expand_field_aliases("inventorBag.inventorNameText:Smith") == (
        "applicationMetaData.inventorBag.inventorNameText:Smith"
    )
    assert expand_field_aliases("patentNumber:11646472 AND filingDate:[2020-01-01 TO 2020-12-31]") == (
        "applicationMetaData.patentNumber:11646472 AND "
        "applicationMetaData.filingDate:[2020-01-01 TO 2020-12-31]"
    )


def test_expand_field_aliases_is_idempotent():
    """Test expand field aliases is idempotent."""
    qualified = "applicationMetaData.patentNumber:11646472"
    assert expand_field_aliases(qualified) == qualified
    assert expand_field_aliases("somepatentNumber:11646472") == "somepatentNumber:11646472"


def test_expand_field_aliases_ignores_quoted_values():
    """Test expand field aliases ignores quoted values."""
    expression = 'inventionTitle:"patentNumber:11646472"'
    assert expand_field_aliases(expression) == (
        'applicationMetaData.inventionTitle:"patentNumber:11646472"'
    )


def test_client_search_expands_field_aliases():
    """Test client search expands field aliases."""
    fake = FakePatentDataClient()
    client = UsptoOpendataClient(client=fake)
    client.search_real(SmartMunch({"expression": "patentNumber:11646472"}), SmartMunch())
    assert fake.search_calls[0]["query"] == "applicationMetaData.patentNumber:11646472"


def test_search_parser_extracts_keywords():
    """Test search parser extracts keywords."""
    parser = USPTOSearchParser(
        'applicationMetaData.inventionTitle:(solar energy) AND '
        'applicationMetaData.firstApplicantName:(ACME)'
    )
    assert parser.keywords == ["solar energy", "ACME"]
    assert parser.keywords_origin == "lucene"
