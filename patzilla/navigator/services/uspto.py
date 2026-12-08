# -*- coding: utf-8 -*-
# (c) 2026 Andreas Motl <andreas.motl@ip-tools.org>
"""
HTTP API for the USPTO Open Data Portal adapter.
"""
import logging

from fastapi import APIRouter, HTTPException, Response

from patzilla.access.generic.exceptions import NoResultsException, ServiceError
from patzilla.access.uspto.expression import USPTOSearchParser
from patzilla.access.uspto.opendata import uspto_opendata_crawl, uspto_opendata_search
from patzilla.navigator.services import handle_generic_exception
from patzilla.navigator.services.util import request_to_options
from patzilla.util.data.container import SmartMunch
from patzilla.util.expression.keywords import keywords_to_response
from patzilla.web.dependencies import Params, UsptoClient

log = logging.getLogger(__name__)

router = APIRouter(tags=["uspto"])


@router.get("/api/status/upstream/uspto/opendata", name="status_uspto",
            summary="Checks USPTO Open Data Portal upstream for a valid response")
def status_upstream_uspto_handler(client: UsptoClient):
    """Check that the ODP API returns results for a known application."""
    data = client.search_real(
        SmartMunch({"expression": "applicationMetaData.applicationNumberText:18045436"}),
        SmartMunch({"limit": 1}),
    )
    assert data.meta.navigator.count_total, "Empty response from USPTO ODP"
    return "OK"


@router.get("/api/uspto/published-data/search", name="uspto-published-data-search",
            summary="USPTO Open Data Portal search interface")
@router.post("/api/uspto/published-data/search", name="uspto-published-data-search",
             summary="USPTO Open Data Portal search interface")
def uspto_published_data_search_handler(response: Response, client: UsptoClient, params: Params):
    """Search patent applications at the USPTO Open Data Portal."""

    expression = params.get("expression", "")
    log.info("USPTO ODP query: %s", expression)

    try:
        offset = int(params.get("range_begin", 0) or 0)
        limit = int(params.get("limit", 25) or 25)
    except (TypeError, ValueError):
        raise ServiceError("uspto-search", "range_begin", "Invalid range or limit value")

    options = SmartMunch({
        "offset": offset,
        "limit": limit,
    })
    request_to_options(params, options)

    query = SmartMunch({"expression": expression})
    parser = USPTOSearchParser(expression)

    try:
        data = uspto_opendata_search(client, query, options)
        keywords_to_response(response, parser)
        return data

    except NoResultsException as ex:
        # Forward the response so the frontend can recognize zero hits.
        response.status_code = 404
        return ex.data

    except Exception as ex:
        message = handle_generic_exception(ex, "uspto-search", expression)
        raise ServiceError("uspto-search", "search", message)


@router.get("/api/uspto/published-data/crawl/{constituents:path}", name="uspto-published-data-crawl",
            summary="USPTO Open Data Portal crawler interface")
@router.get("/api/uspto/published-data/crawl", name="uspto-published-data-crawl",
            summary="USPTO Open Data Portal crawler interface")
def uspto_published_data_crawl_handler(client: UsptoClient, params: Params, constituents: str = "pub-number"):
    """Crawl result numbers from the USPTO Open Data Portal."""

    expression = params.get("expression", "")
    try:
        chunksize = int(params.get("chunksize", 100) or 100)
    except (TypeError, ValueError):
        raise ServiceError("uspto-crawl", "chunksize", "Invalid chunksize value")
    query = SmartMunch({"expression": expression})

    try:
        return uspto_opendata_crawl(client, constituents, query, chunksize)
    except Exception as ex:
        message = handle_generic_exception(ex, "uspto-crawl", expression)
        raise ServiceError("uspto-crawl", "crawl", message)


@router.get("/api/uspto/documents/{document_number}.json", name="uspto-document",
            summary="USPTO ODP document lookup")
def uspto_document_handler(document_number: str, client: UsptoClient):
    """Look up bibliographic data for a US patent, publication, or application."""

    try:
        document = client.get_document(document_number)
    except ValueError as ex:
        raise HTTPException(400, str(ex))

    if document is None:
        raise HTTPException(404, "USPTO ODP document not found: {}".format(document_number))
    return document
