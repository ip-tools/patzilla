# -*- coding: utf-8 -*-
import sys
from datetime import date
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from patzilla.access.generic.exceptions import NoResultsException, SearchException
from patzilla.access.uspto import client as uspto_client
from patzilla.access.uspto.client import (
    UsptoOpendataClient,
    UsptoOpendataNotConfigured,
    UsptoOpendataSearchResponse,
    document_to_publication_number,
    uspto_opendata_crawl,
    uspto_opendata_search,
    wrapper_to_document,
)
from patzilla.access.uspto.clientpool import (
    UsptoOpendataClientPool,
    UsptoOpendataCredentialsGetter,
    create_pool,
)
from patzilla.access.uspto.expression import USPTOExpression, USPTOSearchParser, expand_field_aliases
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
    if wrappers is None:
        wrappers = [make_wrapper()]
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

    def _metadata(self, **kwargs):
        """Record and return canned file wrapper metadata."""
        self.metadata_calls.append(kwargs)
        if callable(self.metadata):
            return self.metadata(**kwargs)
        return self.metadata

    def get_patent(self, patent_number):
        """Resolve a patent number."""
        return self._metadata(patent_number=patent_number)

    def get_publication(self, publication_number):
        """Resolve a publication number."""
        return self._metadata(publication_number=publication_number)

    def get_application_by_number(self, application_number):
        """Resolve an application number."""
        return self._metadata(application_number=application_number)

    def get_IFW_metadata(self, **kwargs):
        """Fail when a lookup fetches the full file wrapper and document bag."""
        raise AssertionError("get_document should use lightweight metadata lookups")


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
    assert document_to_publication_number({"earliest_publication_number": "US20210138233A1"}) == "US20210138233A1"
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
                "earliestPublicationNumber": "US20210138233A1",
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

    assert result.numbers == ["US2021138233A1"]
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
        SmartMunch({"expression": "applicationNumberText:18045436"}),
        SmartMunch({"offset": 10, "limit": 50}),
    )

    assert fake.search_calls == [{
        "query": "applicationNumberText:18045436",
        "sort": None,
        "offset": 10,
        "limit": 50,
    }]
    assert result.meta.navigator.count_total == 1


def test_client_search_expands_inventor_alias():
    """Test client search expands the short inventor alias before querying ODP."""
    fake = FakePatentDataClient()
    client = UsptoOpendataClient(client=fake)

    client.search_real("inventorNameText:Smith", {})

    assert fake.search_calls[0]["query"] == (
        "applicationMetaData.inventorBag.inventorNameText:Smith"
    )


def test_client_search_clamps_page_size():
    """Test client search clamps the page size and reports the effective limit."""
    fake = FakePatentDataClient()
    client = UsptoOpendataClient(client=fake)
    result = client.search_real(SmartMunch({"expression": "test"}), SmartMunch({"limit": 9999}))
    assert fake.search_calls[0]["limit"] == client.pagesize
    assert result.meta.navigator.limit == client.pagesize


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
    assert fake.metadata_calls == [{"publication_number": "*20210138233*"}]


def test_client_lookup_numeric_publication():
    """Test bare publication numbers are normalized before selecting the lookup."""
    fake = FakePatentDataClient(metadata=make_wrapper())
    client = UsptoOpendataClient(client=fake)

    document = client.get_document("2021138233")

    assert document["application_number"] == "18045436"
    assert fake.metadata_calls == [{"publication_number": "*20210138233*"}]


def test_client_lookup_application_series_code():
    """Test series-code application numbers use a direct application lookup."""
    fake = FakePatentDataClient(metadata=make_wrapper())
    client = UsptoOpendataClient(client=fake)

    document = client.get_document("18/511,739")

    assert document["application_number"] == "18045436"
    assert fake.metadata_calls == [{"application_number": "18511739"}]


def test_client_lookup_pct_application():
    """Test PCT application numbers use a direct application lookup."""
    fake = FakePatentDataClient(metadata=make_wrapper())
    client = UsptoOpendataClient(client=fake)

    document = client.get_document("PCT/US2023/067020")

    assert document["application_number"] == "18045436"
    assert fake.metadata_calls == [{"application_number": "PCTUS2023067020"}]


def test_client_lookup_patent():
    """Test client lookup patent."""
    fake = FakePatentDataClient(metadata=make_wrapper())
    client = UsptoOpendataClient(client=fake)
    client.get_document("US11646472")
    assert fake.metadata_calls == [{"patent_number": "11646472"}]


@pytest.mark.parametrize("patent_not_found", [False, True])
def test_client_lookup_application_falls_back(patent_not_found):
    """Test client lookup falls back after either kind of patent miss."""
    from pyUSPTO.exceptions import USPTOApiNotFoundError

    def resolve(**kwargs):
        """Resolve a canned metadata response."""
        if "patent_number" in kwargs:
            if patent_not_found:
                raise USPTOApiNotFoundError("not found")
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


@pytest.mark.parametrize("error", [PermissionError("access denied"), ConnectionError("offline")])
def test_client_lookup_does_not_fall_back_after_other_errors(error):
    """An upstream failure should not trigger an application lookup."""
    def resolve(**kwargs):
        raise error

    fake = FakePatentDataClient(metadata=resolve)
    client = UsptoOpendataClient(client=fake)
    with pytest.raises(type(error)):
        client.get_document("18045436")
    assert fake.metadata_calls == [{"patent_number": "18045436"}]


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


def test_search_response_handles_empty_page():
    """Test an explicit empty result page does not invent a document."""
    response = UsptoOpendataSearchResponse(make_response([], count=3), {"offset": 100, "limit": 25})
    result = response.render()

    assert result.meta.navigator.count_total == 3
    assert result.meta.navigator.count_page == 0
    assert result.details == []


def test_publication_search_filters_upstream_before_paging():
    """Keep application-only hits out of publication search counts and pages."""
    upstream_filter = "(applicationMetaData.earliestPublicationNumber:* OR applicationMetaData.patentNumber:*)"

    class MixedResultsClient(FakePatentDataClient):
        def search_applications(self, **kwargs):
            query, offset, limit = (kwargs[key] for key in ("query", "offset", "limit"))
            wrappers = [
                make_wrapper(application_meta_data=make_meta(patent_number=None, earliest_publication_number=None)),
                make_wrapper(),
            ]
            if query == (
                "(applicationNumberText:18045436 OR applicationMetaData.inventionTitle:widget)"
                f" AND {upstream_filter}"
            ):
                wrappers = wrappers[1:]
            return make_response(wrappers[offset:offset + limit], count=len(wrappers))

    client = UsptoOpendataClient(client=MixedResultsClient())
    query = "applicationNumberText:18045436 OR inventionTitle:widget"
    result = uspto_opendata_search(client, query, {"limit": 1})

    assert result.meta.navigator.count_total == result.meta.navigator.count_page == 1
    assert result.numbers == ["US2021138233"]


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
    assert expression["query"] == "(applicationMetaData.earliestPublicationNumber:*20210138233*)"


def test_expression_patent_number_ambiguous():
    """Test expression patent number ambiguous."""
    expression = USPTOExpression.pair_to_lucene("patentnumber", "US11646472")
    assert "applicationMetaData.patentNumber:11646472" in expression["query"]
    assert "applicationNumberText:11646472" in expression["query"]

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
        "applicationNumberText:*"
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


def test_wrapper_to_document_assembles_person_names():
    """Test wrapper to document assembles names from individual parts."""
    inventor = SimpleNamespace(
        inventor_name_text=None,
        applicant_name_text=None,
        name_prefix="Dr.",
        first_name="Jane",
        middle_name="Q.",
        last_name="Doe",
        name_suffix="Jr.",
    )
    unnamed = SimpleNamespace(
        inventor_name_text=None,
        applicant_name_text=None,
        name_prefix=None,
        first_name=None,
        middle_name=None,
        last_name=None,
        name_suffix=None,
    )
    meta = make_meta(inventor_bag=[inventor, unnamed])
    document = wrapper_to_document(make_wrapper(application_meta_data=meta))
    assert document["inventors"] == ["Dr. Jane Q. Doe Jr."]


def test_wrapper_to_document_collects_assignees():
    """Test wrapper to document collects assignees from assignment records."""
    wrapper = make_wrapper(assignment_bag=[
        {"assignee_bag": [
            {"assignee_name_text": "ACME Corporation"},
            {"assignee_name_text": None},
            {"assignee_name_text": "Beta Industries"},
        ]},
    ])
    assert wrapper_to_document(wrapper)["assignees"] == ["ACME Corporation", "Beta Industries"]


def test_wrapper_to_document_preserves_string_dates():
    """Test wrapper to document passes through already serialized dates."""
    meta = make_meta(filing_date="2019-01-01", grant_date=None)
    document = wrapper_to_document(make_wrapper(application_meta_data=meta))
    assert document["filing_date"] == "2019-01-01"
    assert document["grant_date"] is None


def test_search_response_document_to_family_id_is_empty():
    """Test ODP search responses have no family identifiers."""
    response = UsptoOpendataSearchResponse(make_response(), SmartMunch())
    assert response.document_to_family_id({"patent_number": "11646472"}) == ""


def test_import_pyuspto_reports_missing_package(monkeypatch):
    """Test a missing pyUSPTO installation is reported clearly."""
    monkeypatch.setitem(sys.modules, "pyUSPTO", None)
    with pytest.raises(UsptoOpendataNotConfigured, match="pip install pyUSPTO"):
        uspto_client._import_pyuspto()


def test_pool_creates_and_caches_clients():
    """Test the pool reuses a client only for identical credentials."""
    pool = UsptoOpendataClientPool(base_url="https://api.example")
    client = pool.get("jane", {"api_key": "user-key"})
    assert client.api_key == "user-key"
    assert client.base_url == "https://api.example"
    assert pool.get("jane", {"api_key": "user-key"}) is client
    assert pool.get("jane", {"api_key": "other-key"}) is not client


def test_pool_isolates_vendors_by_credentials():
    """Test vendor clients with different API keys do not share a cache entry."""
    pool = UsptoOpendataClientPool()
    vendor_a = pool.get("vendor", {"api_key": "key-a"})
    vendor_b = pool.get("vendor", {"api_key": "key-b"})

    assert vendor_a is not vendor_b
    assert vendor_a.api_key == "key-a"
    assert vendor_b.api_key == "key-b"


def test_client_builds_pyuspto_client_with_base_url(monkeypatch):
    """Test the adapter forwards a custom base URL to the pyUSPTO config."""
    class FakeConfig:
        """Collect configuration keyword arguments."""
        def __init__(self, **kwargs):
            self.kwargs = kwargs
            self.closed = False

        def close(self):
            """Record that the configuration was closed."""
            self.closed = True

    class FakePatentDataClient:
        """Collect the configuration passed by the adapter."""
        def __init__(self, config):
            self.config = config

    monkeypatch.setattr(uspto_client, "_import_pyuspto", lambda: (FakePatentDataClient, FakeConfig))
    client = UsptoOpendataClient(api_key="test-key", base_url="https://api.example")

    assert isinstance(client.client, FakePatentDataClient)
    assert client.client.config.kwargs == {
        "api_key": "test-key",
        "patent_data_base_url": "https://api.example",
    }

    config = client._config
    assert config is not None
    client.close()
    assert config.closed is True
    assert client._client is None
    assert client._config is None


def test_client_search_interfaces_delegate():
    """Test the generic search interfaces delegate to the ODP implementation."""
    fake = FakePatentDataClient()
    client = UsptoOpendataClient(client=fake)
    expression = "applicationMetaData.patentNumber:11646472"

    assert client.search_method(expression, {}).meta.navigator.count_total == 1
    assert client.search(expression).meta.navigator.count_total == 1
    assert client.search_real(expression).meta.navigator.count_total == 1
    assert fake.search_calls[1:] == [
        {"query": expression, "sort": None, "offset": 0, "limit": 100},
        {"query": expression, "sort": None, "offset": 0, "limit": 100},
    ]


@pytest.mark.parametrize("exception_name, message", [
    ("AuthenticationError", "rejected the API key"),
    ("RateLimitError", "rate limit was exceeded"),
    ("ConnectionError", "connecting to USPTO ODP"),
    ("TimeoutError", "connecting to USPTO ODP"),
    ("RuntimeError", "Error while querying the USPTO Open Data Portal"),
])
def test_user_info_for_exception(exception_name, message):
    """Test upstream exceptions map to actionable user hints."""
    exception = type(exception_name, (Exception,), {})("kaputt")
    assert message in UsptoOpendataClient._user_info_for_exception(exception)


def test_user_info_for_value_error():
    """Test values pyUSPTO cannot read map to a query hint."""
    assert "could not read" in UsptoOpendataClient._user_info_for_exception(
        ValueError("bad number")
    )


def test_client_lookup_short_patent_number():
    """Test seven-digit patent numbers are looked up as granted patents."""
    fake = FakePatentDataClient(metadata=make_wrapper())
    client = UsptoOpendataClient(client=fake)

    document = client.get_document("US2548918")

    assert document["application_number"] == "18045436"
    assert fake.metadata_calls == [{"patent_number": "2548918"}]


def test_client_lookup_returns_none_when_metadata_is_missing():
    """Test a missing metadata response yields no document."""
    fake = FakePatentDataClient(metadata=None)
    client = UsptoOpendataClient(client=fake)
    assert client.get_document("US20210138233") is None


def test_client_lookup_rejects_undecodable_number(monkeypatch):
    """Test numbers that cannot be decoded are rejected."""
    monkeypatch.setattr(uspto_client, "normalize_patent", lambda *args, **kwargs: None)
    monkeypatch.setattr(
        uspto_client, "split_patent_number", lambda *args, **kwargs: {"country": "US", "number": ""})
    client = UsptoOpendataClient(client=FakePatentDataClient())

    with pytest.raises(ValueError, match="Unable to decode"):
        client.get_document("gibberish")


def test_client_lookup_propagates_unexpected_errors():
    """Test unexpected upstream errors are not swallowed."""
    def resolve(**kwargs):
        """Simulate an unexpected upstream failure."""
        raise RuntimeError("kaputt")

    client = UsptoOpendataClient(client=FakePatentDataClient(metadata=resolve))
    with pytest.raises(RuntimeError, match="kaputt"):
        client.get_document("US2548918")


@pytest.mark.parametrize(("requested", "effective"), [(50, 50), (250, 100)])
def test_crawl_helper_delegates(requested, effective):
    """Test the crawl helper delegates to the generic client."""
    client = Mock()
    client.crawl.return_value = ["US11646472"]
    query = SmartMunch({"expression": "applicationMetaData.patentNumber:11646472"})

    assert uspto_opendata_crawl(client, "pub-number", query, requested) == ["US11646472"]
    client.crawl.assert_called_once_with("pub-number", query, effective)


def test_expression_structured_fields():
    """Test applicant, inventor, and classification field expressions."""
    assert USPTOExpression.pair_to_lucene("applicant", "ACME")["query"] == (
        "applicationMetaData.firstApplicantName:(ACME)"
    )
    assert USPTOExpression.pair_to_lucene("inventor", "Jane Doe")["query"] == (
        'applicationMetaData.inventorBag.inventorNameText:("Jane Doe")'
    )
    assert USPTOExpression.pair_to_lucene("class", "G06F or H04L")["query"] == (
        "applicationMetaData.cpcClassificationBag:(G06F* OR H04L*)"
    )
    assert USPTOExpression.pair_to_lucene("applicant", '"Research and Development" oR "East or West"')["query"] == (
        'applicationMetaData.firstApplicantName:("Research and Development" OR "East or West")'
    )
    assert "error" in USPTOExpression.pair_to_lucene("applicant", "   ")


def test_expression_classification_forms():
    """CPC values are normalized to the fixed-width form ODP stores."""
    assert USPTOExpression.pair_to_lucene("class", "H01L21/02")["query"] == (
        'applicationMetaData.cpcClassificationBag:("H01L  21/02")'
    )
    assert USPTOExpression.pair_to_lucene("class", "H01L 21/02")["query"] == (
        'applicationMetaData.cpcClassificationBag:("H01L  21/02")'
    )
    assert USPTOExpression.pair_to_lucene("class", "H01L21")["query"] == (
        "applicationMetaData.cpcClassificationBag:(H01L\\ \\ 21\\/*)"
    )
    assert USPTOExpression.pair_to_lucene("class", "H01L21*")["query"] == (
        "applicationMetaData.cpcClassificationBag:(H01L\\ \\ 21\\/*)"
    )
    assert USPTOExpression.pair_to_lucene("class", "H01L")["query"] == (
        "applicationMetaData.cpcClassificationBag:(H01L*)"
    )
    assert USPTOExpression.pair_to_lucene("class", "H01*")["query"] == (
        "applicationMetaData.cpcClassificationBag:(H01*)"
    )
    assert USPTOExpression.pair_to_lucene("class", "G06F 1/00 or H04L 12/00")["query"] == (
        'applicationMetaData.cpcClassificationBag:("G06F   1/00" OR "H04L  12/00")'
    )
    assert "error" in USPTOExpression.pair_to_lucene("class", "electrodes")


def test_expression_patent_numbers_with_separators():
    """Patent numbers accept US prefixes, separators, and kind codes."""
    expression = USPTOExpression.pair_to_lucene("patentnumber", "US 10,000,000 B2")
    assert "applicationMetaData.patentNumber:10000000" in expression["query"]
    assert "applicationNumberText:10000000" in expression["query"]

    expression = USPTOExpression.pair_to_lucene("patentnumber", "US 2021/0138233 A1")
    assert expression["query"] == (
        "(applicationMetaData.earliestPublicationNumber:*20210138233*)"
    )

    assert USPTOExpression.pair_to_lucene("patentnumber", "D1154285")["query"] == (
        "(applicationMetaData.patentNumber:D1154285)"
    )
    assert USPTOExpression.pair_to_lucene("patentnumber", "RE51038")["query"] == (
        "(applicationMetaData.patentNumber:RE51038)"
    )


def test_expression_patent_number_strips_leading_zeros():
    """ODP stores utility patent numbers without leading zeros."""
    expected = (
        "(applicationMetaData.patentNumber:2548918 OR "
        "applicationNumberText:02548918)"
    )
    assert USPTOExpression.pair_to_lucene("patentnumber", "US02548918")["query"] == expected
    assert USPTOExpression.pair_to_lucene("patentnumber", "02548918")["query"] == expected


def test_expression_application_numbers():
    """Application numbers accept series-code and PCT forms."""
    assert USPTOExpression.pair_to_lucene("patentnumber", "18/511,739")["query"] == (
        "(applicationNumberText:18511739)"
    )
    assert USPTOExpression.pair_to_lucene("patentnumber", "PCT/US2023/067020")["query"] == (
        "(applicationNumberText:PCTUS2023067020)"
    )
    assert USPTOExpression.pair_to_lucene("patentnumber", "PCT/US23/067020")["query"] == (
        "(applicationNumberText:PCTUS2023067020)"
    )


def test_expression_number_lists_keep_thousands_separators():
    """Number lists split between items, not inside formatted numbers."""
    expression = USPTOExpression.pair_to_lucene(
        "patentnumber", "18/511,739, US 10,000,000 B2"
    )
    assert expression["query"] == (
        "(applicationNumberText:18511739 OR "
        "applicationMetaData.patentNumber:10000000 OR "
        "applicationNumberText:10000000)"
    )


def test_expression_patent_numbers_group_with_other_criteria():
    """Keep all number alternatives constrained by the applicant criterion."""
    from patzilla.navigator.services.util import make_expression_filter

    result = make_expression_filter({
        "datasource": "uspto",
        "criteria": {"patentnumber": "US11646472, , US20210138233", "applicant": "ACME"},
    })
    assert result["expression"] == (
        "(applicationMetaData.patentNumber:11646472 OR applicationNumberText:11646472"
        " OR applicationMetaData.earliestPublicationNumber:*20210138233*)"
        " AND applicationMetaData.firstApplicantName:(ACME)"
    )


def test_expression_patent_number_invalid():
    """Test invalid patent numbers and empty expressions are reported."""
    assert "error" in USPTOExpression.pair_to_lucene("patentnumber", "not-a-number")
    assert "error" in USPTOExpression.pair_to_lucene("patentnumber", ", ,")


def test_expression_patent_number_short():
    """A short patent number queries the numeric patent field."""
    assert USPTOExpression.pair_to_lucene("patentnumber", "US2548918")["query"] == (
        "(applicationMetaData.patentNumber:2548918)"
    )


def test_expression_patent_number_rejects_foreign():
    """Foreign numbers are rejected instead of being queried as US documents."""
    expression = USPTOExpression.pair_to_lucene("patentnumber", "EP11646472")
    assert expression["error"] is True
    assert "only supports US patent numbers" in expression["message"]


def test_expression_country_empty():
    """Test an empty country criterion adds no constraint."""
    assert USPTOExpression.pair_to_lucene("country", "")["query"] == (
        "applicationNumberText:*"
    )


def test_expression_single_date_and_invalid_date():
    """Test single dates are formatted and invalid dates are reported."""
    assert USPTOExpression.pair_to_lucene("pubdate", "2020-05-01")["query"] == (
        "applicationMetaData.earliestPublicationDate:2020-05-01"
    )
    assert "error" in USPTOExpression.pair_to_lucene("appdate", "not-a-date")


def test_expand_field_aliases_handles_empty_expression():
    """Test empty expressions pass through unchanged."""
    assert expand_field_aliases(None) is None
    assert expand_field_aliases("") == ""

