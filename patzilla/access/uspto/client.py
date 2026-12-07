# -*- coding: utf-8 -*-
# (c) 2026 Andreas Motl <andreas.motl@ip-tools.org>
"""
Convenience aliases for the USPTO Open Data Portal adapter.

The implementation lives in :mod:`patzilla.access.uspto.opendata`.
"""
from patzilla.access.uspto.opendata import (  # noqa: F401
    UsptoOpendataClient,
    UsptoOpendataClientPool,
    UsptoOpendataCredentialsGetter,
    UsptoOpendataNotConfigured,
    UsptoOpendataSearchResponse,
    create_pool,
    document_to_publication_number,
    uspto_opendata_crawl,
    uspto_opendata_search,
    wrapper_to_document,
)
from patzilla.access.uspto.ppubs import (  # noqa: F401
    PpubsSession,
    build_pdf_url,
    document_candidates,
)

# Shorter names for callers that prefer the generic data source naming scheme.
UsptoClient = UsptoOpendataClient
UsptoClientPool = UsptoOpendataClientPool
UsptoCredentialsGetter = UsptoOpendataCredentialsGetter
UsptoSearchResponse = UsptoOpendataSearchResponse

__all__ = [
    "PpubsSession",
    "UsptoClient",
    "UsptoClientPool",
    "UsptoCredentialsGetter",
    "UsptoOpendataClient",
    "UsptoOpendataClientPool",
    "UsptoOpendataCredentialsGetter",
    "UsptoOpendataNotConfigured",
    "UsptoOpendataSearchResponse",
    "UsptoSearchResponse",
    "build_pdf_url",
    "create_pool",
    "document_candidates",
    "document_to_publication_number",
    "uspto_opendata_crawl",
    "uspto_opendata_search",
    "wrapper_to_document",
]
