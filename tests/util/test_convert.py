from io import BytesIO
from typing import Generator

import pytest
from PIL import Image, ImageDraw
from pathlib import Path
from pypdf import PdfReader
from pypdf.generic import Destination

from patzilla.util.image.convert import (
    pdf_extract_image,
    pdf_join,
    pdf_make_metadata,
    pdf_set_metadata,
    png_resize,
    to_pdf,
    to_png,
)


@pytest.fixture
def tiff(tmp_path) -> Generator[Path, None, None]:
    """Provide a dummy image in TIFF format."""
    path = tmp_path / "test.tiff"
    with Image.new(mode="RGB", size=(25, 25)) as img:
        draw = ImageDraw.Draw(img)
        draw.line((0, 0) + img.size, fill=128)
        img.save(path)
    yield path


def test_to_png(tiff):
    """Test converting to PNG."""
    png = to_png(tiff)
    assert png.read(20).startswith(b"\x89PNG")


def test_to_pdf(tiff):
    """Test converting to PDF."""
    payload = to_pdf(tiff).read()
    assert payload.startswith(b"%PDF-1.4")
    assert len(PdfReader(BytesIO(payload)).pages) == 1
    assert to_pdf(BytesIO(tiff.read_bytes())).read().startswith(b"%PDF-1.4")


def test_png_resize(tiff):
    """Test resizing PNG."""
    png = to_png(tiff)
    png = png_resize(png, 12)
    assert png[:20].startswith(b"\x89PNG")


def test_pdf_join(tiff):
    """Test joining PDFs."""
    pdf_single = to_pdf(tiff).read()
    pdf = pdf_join([pdf_single, pdf_single])
    assert pdf[:20].startswith(b"%PDF-1.4")
    assert len(PdfReader(BytesIO(pdf)).pages) == 2


def test_pdf_extract_image(tiff):
    """Test extracting the first embedded PDF image."""
    pdf = to_pdf(tiff).read()

    image_payload = pdf_extract_image(pdf)
    assert image_payload.startswith((b"II*\x00", b"MM\x00*"))
    with Image.open(BytesIO(image_payload)) as image:
        assert image.size == (25, 25)

    png_payload = pdf_extract_image(pdf, format="png")
    assert png_payload.startswith(b"\x89PNG")


def test_pdf_set_metadata(tiff):
    """Test setting PDF metadata and bookmarks."""
    pdf = pdf_join([to_pdf(tiff).read(), to_pdf(tiff).read()])
    metadata = pdf_make_metadata(
        "title",
        "ip-navigator:digi42",
        [
            {"@name": "SEARCH_REPORT", "@start-page": "1"},
            {"@name": "DRAWINGS", "@start-page": "2"},
        ],
    )
    pdf = pdf_set_metadata(pdf, metadata)
    assert pdf[:20].startswith(b"%PDF-1.4")

    reader = PdfReader(BytesIO(pdf))
    assert reader.metadata is not None
    assert reader.metadata.title == "title"
    assert reader.metadata.producer == "ip-navigator:digi42"
    assert "/ModDate" not in reader.metadata
    outline = [item for item in reader.outline if isinstance(item, Destination)]
    assert [item.title for item in outline] == ["Search-report", "Drawings"]
    assert [reader.get_destination_page_number(item) for item in outline] == [0, 1]
