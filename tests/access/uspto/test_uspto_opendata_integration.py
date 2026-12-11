# -*- coding: utf-8 -*-
"""
Integration tests for the USPTO Open Data Portal adapter.

The ODP API requires an API key. These tests are skipped gracefully when the
``USPTO_API_KEY`` environment variable is not set, so the regular test suite
can run without credentials.
"""
import os

import pytest

from patzilla.access.uspto.opendata import UsptoOpendataClient
from patzilla.util.data.container import SmartMunch

pytestmark = pytest.mark.skipif(
    not os.environ.get("USPTO_API_KEY"),
    reason="No USPTO API key provided",
)


@pytest.fixture(scope="module")
def client():
    """Provide a live ODP client."""
    pytest.importorskip("pyUSPTO")
    client = UsptoOpendataClient(api_key=os.environ["USPTO_API_KEY"])
    try:
        yield client
    finally:
        client.close()


def test_search_application_by_number(client):
    """Test search application by number."""
    result = client.search_real(
        SmartMunch({"expression": "applicationNumberText:18045436"}),
        SmartMunch({"limit": 5}),
    )
    assert result.meta.navigator.count_total >= 1
    assert result.numbers
    assert all(number.startswith("US") for number in result.numbers)


def test_search_patent_by_number(client):
    """Test search patent by number."""
    result = client.search_real(
        SmartMunch({"expression": "applicationMetaData.patentNumber:11646472"}),
        SmartMunch({"limit": 5}),
    )
    assert result.meta.navigator.count_total >= 1
    assert any(document["patent_number"] == "11646472" for document in result.details)


def test_search_without_results(client):
    """Test search without results."""
    result = client.search_real(
        SmartMunch({"expression": "applicationNumberText:00000000"}),
        SmartMunch({"limit": 5}),
    )
    assert result.meta.navigator.count_total == 0


def test_document_lookup(client):
    """Test document lookup."""
    document = client.get_document("US11646472")
    assert document is not None
    assert document["patent_number"] == "11646472"
    assert document["application_number"]
    assert document["title"]
