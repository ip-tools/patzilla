# -*- coding: utf-8 -*-
"""
Live tests for direct PPUBS PDF downloads.

These tests use a real PPUBS session and consume a small amount of the public
rate limit. Enable them explicitly::

    PPUBS_LIVE_TESTS=1 pytest tests/access/uspto/test_uspto_ppubs_integration.py
"""
import os

import pytest

from patzilla.access.uspto.pdf import fetch_pdf

pytestmark = pytest.mark.skipif(
    os.environ.get("PPUBS_LIVE_TESTS") != "1",
    reason="Set PPUBS_LIVE_TESTS=1 to run live PPUBS tests",
)


def test_fetch_grant_pdf():
    """Test fetch grant pdf."""
    pdf = fetch_pdf("US12776232B2")
    assert pdf.startswith(b"%PDF")


def test_fetch_application_pdf():
    """Test fetch application pdf."""
    pdf = fetch_pdf("US20140071638A1")
    assert pdf.startswith(b"%PDF")
