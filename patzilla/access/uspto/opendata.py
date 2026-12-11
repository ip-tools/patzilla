# -*- coding: utf-8 -*-
# (c) 2026 Andreas Motl <andreas.motl@ip-tools.org>
"""
Access the USPTO Open Data Portal (ODP) through `pyUSPTO`.

The adapter exposes the ODP Patent Data API as a PatZilla search backend. It
translates PatZilla's search response contract into ODP responses, and offers
helpers for looking up applications and publication documents by number.

- https://data.uspto.gov/
- https://github.com/DunlapCoddingPC/pyUSPTO

Synopsis
========
::

    # Search for an application by number.
    python -m patzilla.access.uspto.opendata search "applicationNumberText:18045436"

    # Look up a document by number.
    python -m patzilla.access.uspto.opendata document US11646472

The adapter requires an API key for the USPTO Open Data Portal. Configure it
using the ``[datasource:uspto]`` section, or the ``USPTO_API_KEY`` environment
variable.
"""
import datetime
import hashlib
import logging
import os
import typing as t
from collections import OrderedDict

from munch import Munch
from starlette.exceptions import HTTPException

from patzilla.access.generic.credentials import AbstractCredentialsGetter
from patzilla.access.generic.exceptions import GenericAdapterException, NoResultsException
from patzilla.access.generic.search import GenericSearchClient, GenericSearchResponse
from patzilla.access.uspto.expression import expand_field_aliases
from patzilla.util.data.container import SmartMunch
from patzilla.util.numbers.common import split_patent_number
from patzilla.util.numbers.normalize import normalize_patent

logger = logging.getLogger(__name__)

DEFAULT_PAGE_SIZE = 100
DEFAULT_MAX_HITS = 10000
_PUBLICATION_FILTER = "(applicationMetaData.earliestPublicationNumber:* OR applicationMetaData.patentNumber:*)"


class UsptoOpendataException(GenericAdapterException):
    """Base exception for the USPTO Open Data Portal adapter."""


class UsptoOpendataNotConfigured(UsptoOpendataException):
    """The adapter is not configured, or ``pyUSPTO`` is not available."""


def _import_pyuspto():
    """Import ``pyUSPTO`` lazily, so PatZilla can start without the adapter."""
    try:
        from pyUSPTO import PatentDataClient, USPTOConfig
    except ImportError as ex:
        raise UsptoOpendataNotConfigured(
            "The pyUSPTO package is not installed. "
            "Install it using `pip install pyUSPTO` to enable the USPTO Open Data Portal adapter."
        ) from ex
    return PatentDataClient, USPTOConfig


def _get(item, name, default=None):
    """Read an attribute or dictionary key, whichever is available."""
    if item is None:
        return default
    if isinstance(item, dict):
        return item.get(name, default)
    return getattr(item, name, default)


def _isoformat(value):
    """Serialize dates and datetimes to ISO format, passing through strings."""
    if value is None:
        return None
    if isinstance(value, (datetime.date, datetime.datetime)):
        return value.isoformat()
    return str(value)


def _person_name(person):
    """Compute a display name from a pyUSPTO person record."""
    name = _get(person, "inventor_name_text") or _get(person, "applicant_name_text")
    if name:
        return name
    parts = [
        _get(person, "name_prefix"),
        _get(person, "first_name"),
        _get(person, "middle_name"),
        _get(person, "last_name"),
        _get(person, "name_suffix"),
    ]
    return " ".join(part for part in parts if part)


def _wrapper_assignees(wrapper):
    """Collect assignee names from all assignment records of a file wrapper."""
    names = []
    for assignment in _get(wrapper, "assignment_bag", []) or []:
        for assignee in _get(assignment, "assignee_bag", []) or []:
            name = _get(assignee, "assignee_name_text")
            if name:
                names.append(name)
    return names


def wrapper_to_document(wrapper):
    """
    Project a ``pyUSPTO`` ``PatentFileWrapper`` onto a plain dictionary.

    The result carries bibliographic data and is used both by the search
    response adapter and the document lookup API.
    """
    meta = _get(wrapper, "application_meta_data")
    application_number = _get(wrapper, "application_number_text")
    document = OrderedDict([
        ("application_number", application_number),
        ("patent_number", _get(meta, "patent_number")),
        ("earliest_publication_number", _get(meta, "earliest_publication_number")),
        ("title", _get(meta, "invention_title")),
        ("application_type", _get(meta, "application_type_label_name")),
        ("application_status", _get(meta, "application_status_description_text")),
        ("application_status_date", _isoformat(_get(meta, "application_status_date"))),
        ("filing_date", _isoformat(_get(meta, "filing_date"))),
        ("effective_filing_date", _isoformat(_get(meta, "effective_filing_date"))),
        ("grant_date", _isoformat(_get(meta, "grant_date"))),
        ("earliest_publication_date", _isoformat(_get(meta, "earliest_publication_date"))),
        ("pct_publication_number", _get(meta, "pct_publication_number")),
        ("pct_publication_date", _isoformat(_get(meta, "pct_publication_date"))),
        ("inventors", [name for name in (_person_name(person) for person in (_get(meta, "inventor_bag") or [])) if name]),
        ("applicants", [name for name in (_person_name(person) for person in (_get(meta, "applicant_bag") or [])) if name]),
        ("assignees", _wrapper_assignees(wrapper)),
        ("cpc_classifications", list(_get(meta, "cpc_classification_bag") or [])),
        ("uspc_classification", _get(meta, "uspc_symbol_text")),
        ("examiner", _get(meta, "examiner_name_text")),
        ("art_unit", _get(meta, "group_art_unit_number")),
    ])
    if application_number:
        document["url"] = "https://data.uspto.gov/patent-file-wrapper/{}".format(application_number)
    return document


def document_to_publication_number(document):
    """
    Compute a publication number from an ODP document record.

    Prefer the pre-grant publication when present. ODP can already include
    the country prefix and kind code on publication numbers.
    """
    number = _get(document, "earliest_publication_number") or _get(document, "patent_number")
    if not number:
        return None
    return "US{}".format(number.removeprefix("US"))


class UsptoOpendataSearchResponse(GenericSearchResponse):
    """Translate an ODP ``PatentDataResponse`` into PatZilla's search response."""

    def read(self):
        """Populate metadata and documents from an ODP response."""
        count = int(_get(self.input, "count", 0) or 0)
        wrappers = _get(self.input, "patent_file_wrapper_data_bag", []) or []
        self.meta.upstream.update({
            "name": "uspto",
            "count": count,
            "request_identifier": _get(self.input, "request_identifier"),
        })
        self.meta.navigator.count_total = count
        self.meta.navigator.count_page = len(wrappers)
        self.meta.navigator.offset = int(self.options.get("offset", 0) or 0)
        self.meta.navigator.limit = int(self.options.get("limit", DEFAULT_PAGE_SIZE) or DEFAULT_PAGE_SIZE)
        self.meta.navigator.max_hits = int(self.options.get("max_hits", DEFAULT_MAX_HITS) or DEFAULT_MAX_HITS)
        self.meta.navigator.postprocess = SmartMunch()

        self.documents = [wrapper_to_document(wrapper) for wrapper in wrappers]
        self.read_documents()

    def document_to_number(self, document: t.Dict[str, t.Any]) -> str:
        """Return the preferred publication number for a search hit."""
        return t.cast(str, document_to_publication_number(document))

    def document_to_family_id(self, document: t.Dict[str, t.Any]) -> str:
        """Return an empty family id; ODP has no INPADOC family identifiers."""
        return ""


class UsptoOpendataCredentialsGetter(AbstractCredentialsGetter):
    """Discover USPTO ODP credentials from settings or environment variables."""

    @staticmethod
    def from_settings(datasource_settings):
        """Read the API key from datasource settings."""
        datasource = datasource_settings.datasource
        settings = datasource.get("uspto", {})
        api_key = settings.get("api_key")
        if not api_key:
            raise KeyError("No USPTO API key configured")
        return {"api_key": api_key}

    @staticmethod
    def from_environment():
        """Read the API key from the ``USPTO_API_KEY`` environment variable."""
        api_key = os.environ.get("USPTO_API_KEY")
        if not api_key:
            raise KeyError("USPTO_API_KEY is not set")
        return {"api_key": api_key}


class UsptoOpendataClientPool:
    """USPTO ODP client pool, holding one client per credentials context."""

    def __init__(self, api_key=None, base_url=None):
        """Initialize the pool with optional fallback settings."""
        logger.info("Creating upstream client pool for USPTO ODP")
        self.api_key = api_key
        self.base_url = base_url
        self.clients = {}

    def get(self, identifier, credentials=None):
        """Return a client for a credentials context, creating it on first use."""
        cache_key = self._cache_key(identifier, credentials)
        if cache_key not in self.clients:
            if credentials is None:
                raise HTTPException(401, "Unable to discover credentials for USPTO ODP. identifier={}".format(identifier))
            logger.info("Creating upstream client for USPTO ODP. identifier={}".format(identifier))
            self.clients[cache_key] = UsptoOpendataClient(
                api_key=credentials["api_key"],
                base_url=self.base_url,
            )
        return self.clients.get(cache_key)

    @staticmethod
    def _cache_key(identifier, credentials):
        """Build a client cache key that isolates different credentials."""
        api_key = (credentials or {}).get("api_key") or ""
        fingerprint = hashlib.sha256(api_key.encode("utf-8")).hexdigest()
        return identifier, fingerprint


class UsptoOpendataClient(GenericSearchClient):
    """Low-level adapter to the USPTO Open Data Portal Patent Data API."""

    def __init__(self, api_key=None, base_url=None, client=None):
        """Initialize the adapter; the ``pyUSPTO`` client is created lazily."""
        self.backend_name = "uspto"
        self.crawl_max_count = DEFAULT_MAX_HITS
        self.pagesize = DEFAULT_PAGE_SIZE

        self.api_key = api_key or os.environ.get("USPTO_API_KEY")
        self.base_url = base_url
        self._client = client
        self._config = None

    @property
    def client(self):
        """Provide the ``pyUSPTO`` client, creating it on first use."""
        if self._client is None:
            if not self.api_key:
                raise UsptoOpendataNotConfigured(
                    "No USPTO API key configured. Set the `api_key` setting in `[datasource:uspto]`, "
                    "or the `USPTO_API_KEY` environment variable."
                )
            PatentDataClient, USPTOConfig = _import_pyuspto()
            config_kwargs = {"api_key": self.api_key}
            if self.base_url:
                config_kwargs["patent_data_base_url"] = self.base_url
            self._config = USPTOConfig(**config_kwargs)
            self._client = PatentDataClient(config=self._config)
        return self._client

    def close(self):
        """Close the underlying HTTP session."""
        if self._config is not None:
            self._config.close()
            self._config = None
            self._client = None

    def search_method(self, query: t.Union[str, Munch], options: t.Optional[t.Dict]) -> SmartMunch:
        """Run a search through the generic search client interface."""
        return uspto_opendata_search(self, query, options)

    def search(self, query, options=None):
        """Run a search against ODP."""
        return self.search_real(query, options=options)

    def search_real(self, query, options=None):
        """Run a search against the ODP Patent Data API."""
        if isinstance(query, str):
            query = SmartMunch({"expression": query})
        query = query or SmartMunch()

        options = SmartMunch.munchify(options or {})
        options.setdefault("offset", 0)
        options.setdefault("limit", self.pagesize)
        options.setdefault("max_hits", self.crawl_max_count)

        offset = int(options.offset or 0)
        limit = min(int(options.limit or self.pagesize), self.pagesize)
        options.limit = limit
        expression = expand_field_aliases(query.get("expression") or None)
        sort = options.get("sort") or None

        logger.info(
            "uspto: searching documents, expression='%s', offset=%s, limit=%s",
            expression, offset, limit,
        )

        try:
            response = self.client.search_applications(
                query=expression,
                sort=sort,
                offset=offset,
                limit=limit,
            )
        except UsptoOpendataNotConfigured:
            raise
        except Exception as ex:
            if "NotFound" in ex.__class__.__name__:
                response = SmartMunch({"count": 0, "patent_file_wrapper_data_bag": []})
            else:
                raise self.search_failed(
                    ex=ex,
                    user_info=self._user_info_for_exception(ex),
                    meta={"expression": expression, "offset": offset, "limit": limit},
                )

        result = UsptoOpendataSearchResponse(response, options).render()
        logger.info("uspto: search succeeded. count=%s", result.meta.navigator.count_total)
        return result

    @staticmethod
    def _user_info_for_exception(ex):
        """Map a ``pyUSPTO`` exception to a user-facing hint."""
        name = ex.__class__.__name__
        if "Auth" in name:
            return "USPTO ODP rejected the API key. Please check the configured credentials."
        if "RateLimit" in name:
            return "The USPTO ODP rate limit was exceeded. Please try again later."
        if "Connection" in name or "Timeout" in name:
            return "Error or timeout while connecting to USPTO ODP. The service might be offline."
        return "Error while querying the USPTO Open Data Portal."

    def get_application(self, application_number):
        """Look up a patent application by application number."""
        return self.client.get_IFW_metadata(application_number=application_number)

    def get_publication(self, publication_number):
        """Look up an application by pre-grant publication number."""
        return self.client.get_IFW_metadata(publication_number=publication_number)

    def get_patent(self, patent_number):
        """Look up an application by granted patent number."""
        return self.client.get_IFW_metadata(patent_number=patent_number)

    def get_document(self, document_number):
        """
        Look up an application by any USPTO document number and return a projection.

        The method accepts granted patent numbers, pre-grant publication numbers,
        and application numbers. It returns ``None`` when the document cannot be
        found.
        """
        raw_number = (document_number or "").strip()
        normalized = normalize_patent(raw_number, for_ops=False)
        if not normalized and raw_number.isdigit():
            # Bare numbers carry no country prefix. Restore it before
            # normalization, so publication numbers regain their leading zero.
            normalized = normalize_patent("US" + raw_number, for_ops=False)
        document = split_patent_number(normalized or raw_number)

        if not document or document.get("country") not in (None, "", "US"):
            raise ValueError("USPTO ODP only supports US documents: {}".format(document_number))

        number = document.get("number")
        if not number:
            raise ValueError("Unable to decode USPTO document number: {}".format(document_number))

        wrapper = None
        try:
            if len(number) >= 11 and number.startswith("20"):
                wrapper = self.get_publication(number)
            elif len(number) <= 7:
                wrapper = self.get_patent(number)
            else:
                try:
                    wrapper = self.get_patent(number)
                except Exception as ex:
                    if "NotFound" not in ex.__class__.__name__:
                        raise
                if wrapper is None:
                    wrapper = self.get_application(number)
        except Exception as ex:
            if "NotFound" in ex.__class__.__name__:
                return None
            raise

        if wrapper is None:
            return None
        return wrapper_to_document(wrapper)


def create_pool(datasource_settings):
    """
    Create an ODP client pool when the adapter is configured.

    The pool is created even when no system-wide API key is available, so
    per-user credentials can still be used. When no credentials can be
    discovered during a request, ``resolve_client`` returns ``None`` and the
    data source is skipped gracefully.
    """
    settings = datasource_settings.datasource.get("uspto", {}) if datasource_settings else {}
    api_key = settings.get("api_key") or os.environ.get("USPTO_API_KEY")
    base_url = settings.get("api_uri") or os.environ.get("USPTO_PATENT_DATA_BASE_URL")

    if not api_key:
        logger.info("USPTO ODP adapter has no system-wide API key, per-user credentials may still be used")

    return UsptoOpendataClientPool(api_key=api_key, base_url=base_url)


def uspto_opendata_search(client, query, options=None):
    """Search for published documents and signal empty results."""
    query = SmartMunch(expression=query) if isinstance(query, str) else SmartMunch(query or {})
    expression = query.get("expression")
    # Filter before upstream pagination so both the total and the ranks agree
    # with the documents that can be displayed or exported by publication number.
    query.expression = f"({expression}) AND {_PUBLICATION_FILTER}" if expression else _PUBLICATION_FILTER
    data = client.search_real(query, options=options or SmartMunch())
    if data.meta.navigator.count_total == 0:
        raise NoResultsException("No results", data=data)
    return data


def uspto_opendata_crawl(client, constituents, query, chunksize):
    """Crawl ODP search results."""
    if chunksize < 1:
        raise ValueError("chunksize must be positive")
    return client.crawl(constituents, query, min(chunksize, DEFAULT_PAGE_SIZE))


def main():  # pragma: no cover
    """Command line interface for ad-hoc queries against the ODP API."""
    import json
    import sys

    from patzilla.boot.config import BootConfiguration
    from patzilla.boot.framework import setup_environment

    if len(sys.argv) < 3:
        print("Usage: python -m patzilla.access.uspto.opendata search <expression>")
        print("       python -m patzilla.access.uspto.opendata document <number>")
        raise SystemExit(1)

    action, value = sys.argv[1], sys.argv[2]
    env = setup_environment(bootconfiguration=BootConfiguration(datasources=["uspto"]))
    client = env["state"].client("uspto")
    if client is None:
        raise SystemExit("USPTO ODP is not configured. Set USPTO_API_KEY.")

    if action == "search":
        result = client.search_real(SmartMunch({"expression": value}), SmartMunch({"limit": 10}))
        print(json.dumps(result, indent=2, default=str))
    elif action == "document":
        print(json.dumps(client.get_document(value), indent=2, default=str))
    else:
        raise SystemExit("Unknown action: {}".format(action))


if __name__ == "__main__":  # pragma: no cover
    main()
