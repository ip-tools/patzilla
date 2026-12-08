# -*- coding: utf-8 -*-
# (c) 2022 Andreas Motl <andreas.motl@ip-tools.org>
"""
Validate PDF document acquisition from USPTO servers.
"""
import os
import re

import pytest
from munch import Munch
from starlette.exceptions import HTTPException

from patzilla.access.uspto.image import fetch_first_drawing
from patzilla.access.uspto.pdf import fetch_pdf, document_viewer_url, png_url, fetch_url, get_reference_type, \
    UsptoPdfReferenceType, UsptoPdfSection, UsptoDocumentAccess
from patzilla.util.numbers.common import split_patent_number


pytestmark = pytest.mark.skipif(
    os.environ.get("USPTO_LIVE_TESTS") != "1",
    reason="Set USPTO_LIVE_TESTS=1 to run live USPTO tests",
)

PDF_HEADER = b"%PDF"
PNG_HEADER = b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR"
TIFF_HEADER_LITTLE_ENDIAN = b"\x49\x49\x2a\x00"


class TestFetchResourceValid:
    """Test valid USPTO document resources."""

    # TODO: What about US design documents?
    #       Works: USD283336S, USD283316S
    #       Fails: USD283334S, USD283338S, USD283362S

    @pytest.mark.slow
    def test_full_pdf_application(self):
        """Test full pdf application."""
        pdf = fetch_pdf("US20140071638A1")
        assert pdf.startswith(PDF_HEADER)

    @pytest.mark.slow
    def test_full_pdf_publication(self):
        # US2548918 has only 240k, which is great for testing.
        """Test full pdf publication."""
        pdf = fetch_pdf("US2548918")
        assert pdf.startswith(PDF_HEADER)

    @pytest.mark.slow
    def test_first_drawing_application(self):
        """Test first drawing application."""
        drawing = fetch_first_drawing("US20140071638A1")
        assert drawing.startswith(PNG_HEADER)

    @pytest.mark.slow
    def test_first_drawing_publication_patent(self):
        # US2548918 has only 240k, which is great for testing.
        """Test first drawing publication patent."""
        drawing = fetch_first_drawing(split_patent_number("US2548918"))
        assert drawing.startswith(PNG_HEADER)

    @pytest.mark.slow
    def test_first_drawing_publication_design(self):
        # USD283349S has only 65k, which is great for testing.
        """Test first drawing publication design."""
        drawing = fetch_first_drawing(split_patent_number("USD283349S"))
        assert drawing.startswith(PNG_HEADER)


class TestFetchResourceInvalid:
    """Test missing USPTO document resources."""

    @pytest.mark.slow
    def test_full_pdf_application_notfound_zero(self):
        """Test full pdf application notfound zero."""
        with pytest.raises(HTTPException) as ex:
            fetch_pdf("US0000000000")
        assert ex.match("Resource .+ not found")

    @pytest.mark.slow
    def test_full_pdf_publication_notfound_zero(self):
        """Test full pdf publication notfound zero."""
        with pytest.raises(HTTPException) as ex:
            fetch_pdf("US0000000")
        assert ex.match("Resource .+ not found")

    @pytest.mark.slow
    def test_full_pdf_application_notfound_one(self):
        """Test full pdf application notfound one."""
        with pytest.raises(HTTPException) as ex:
            fetch_pdf("US0000000001")
        assert ex.match("Resource .+ not found")

    @pytest.mark.slow
    def test_full_pdf_publication_notfound_one(self):
        """Test full pdf publication notfound one."""
        with pytest.raises(HTTPException) as ex:
            fetch_pdf("US0000001")
        assert ex.match("Resource .+ not found")


class TestDocumentViewerUrlValid:
    """Test valid USPTO document viewer URLs."""

    @pytest.mark.slow
    def test_application(self):
        """Test application."""
        assert document_viewer_url("US2022110447A1") == {
            'origin': 'USPTO',
            'location': 'https://ppubs.uspto.gov/dirsearch-public/image-conversion/convert?url=us-pgpub/US/2022/0110/447/00000001.tif',
        }

    @pytest.mark.slow
    def test_publication(self):
        """Test publication."""
        assert document_viewer_url("US2548918") == {
            'origin': 'USPTO',
            'location': 'https://ppubs.uspto.gov/dirsearch-public/image-conversion/convert?url=uspat/US/02/548/918/00000001.tif',
        }


class TestDocumentViewerUrlInvalid:
    """Test invalid USPTO document viewer URLs."""

    @pytest.mark.slow
    def test_application_zeros(self):
        """Test application zeros."""
        with pytest.raises(HTTPException) as ex:
            document_viewer_url("US0000000000")
        ex.match("Resource .+ not found")

    @pytest.mark.slow
    def test_publication_zeros(self):
        """Test publication zeros."""
        with pytest.raises(HTTPException) as ex:
            document_viewer_url("US0000000")
        ex.match("Resource .+ not found")

    @pytest.mark.slow
    def test_application_one(self):
        """Test application one."""
        with pytest.raises(HTTPException) as ex:
            document_viewer_url("US0000000001")
        ex.match("Resource .+ not found")

    @pytest.mark.slow
    def test_publication_one(self):
        """Test publication one."""
        with pytest.raises(HTTPException) as ex:
            document_viewer_url("US0000001")
        ex.match("Resource .+ not found")


def test_pdf_index_application_valid(caplog):
    """Test pdf index application valid."""
    section_url_map = UsptoDocumentAccess("US20140071638A1").pdf_index()
    assert section_url_map[UsptoPdfSection.DRAWINGS] == \
           "https://ppubs.uspto.gov/dirsearch-public/image-conversion/convert?url=us-pgpub/US/2014/0071/638/00000002.tif"


def test_pdf_index_publication_valid(caplog):
    """Test pdf index publication valid."""
    section_url_map = UsptoDocumentAccess("US2548918").pdf_index()
    assert section_url_map[UsptoPdfSection.DRAWINGS] == \
           "https://ppubs.uspto.gov/dirsearch-public/image-conversion/convert?url=uspat/US/02/548/918/00000001.tif"


def test_pdf_index_application_unknown(caplog):
    """Test pdf index application unknown."""
    section_url_map = UsptoDocumentAccess("US2022110447A1").pdf_index(include=-99)
    assert not section_url_map
    assert "Unable to compute PDF section map for document US2022110447A1" in caplog.messages


def test_pdf_index_publication_unknown(caplog):
    """Test pdf index publication unknown."""
    section_url_map = UsptoDocumentAccess("US2548918").pdf_index(include=-99)
    assert not section_url_map
    assert "Unable to compute PDF section map for document US2548918" in caplog.messages


def test_pdf_url_invalid():
    """Test pdf url invalid."""
    assert png_url(None) is None


def test_fetch_url_failure():
    """Test fetch url failure."""
    with pytest.raises(HTTPException) as ex:
        assert fetch_url("https://httpbin.org/status/500") is None
    ex.match("Accessing resource at .+ failed. status=500, response=")


def test_get_reference_type_valid():
    """Test get reference type valid."""
    assert get_reference_type(Munch(number="2022110447")) == UsptoPdfReferenceType.APPLICATION
    assert get_reference_type(Munch(number="2548918")) == UsptoPdfReferenceType.PUBLICATION
    assert get_reference_type(Munch(number=1)) == UsptoPdfReferenceType.PUBLICATION
    assert get_reference_type(split_patent_number("US2007231208A1")) == UsptoPdfReferenceType.APPLICATION
    assert get_reference_type(split_patent_number("US10194689B2")) == UsptoPdfReferenceType.PUBLICATION


def test_get_reference_type_invalid():
    """Test get reference type invalid."""
    with pytest.raises(ValueError) as ex:
        get_reference_type(None)
    assert ex.match(re.escape("Unknown document reference type: None"))

    with pytest.raises(ValueError) as ex:
        get_reference_type(Munch())
    assert ex.match(re.escape("Unknown document reference type:"))

    with pytest.raises(ValueError) as ex:
        get_reference_type(Munch(number=None))
    assert ex.match(re.escape("Unknown document reference type:"))
