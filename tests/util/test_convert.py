from io import BytesIO
from struct import pack
from typing import Generator

import pytest
from PIL import Image, ImageDraw
from pathlib import Path
from pypdf import PdfReader
from pypdf.generic import Destination

from patzilla.util.image.convert import (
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


def test_to_png_rewinds_stream(tiff):
    """Test converting a stream that is not positioned at its start."""
    for position in (1, len(tiff.read_bytes())):
        stream = BytesIO(tiff.read_bytes())
        stream.seek(position)
        png = to_png(stream)
        assert png.read(20).startswith(b"\x89PNG")


def test_to_png_converts_cmyk():
    """Test converting an image mode that PNG cannot encode directly."""
    payload = BytesIO()
    with Image.new(mode="CMYK", size=(25, 25)) as image:
        image.save(payload, "TIFF")
    payload.seek(0)

    png = to_png(payload)
    assert png.read(20).startswith(b"\x89PNG")


def test_to_png_preserves_16bit_integer_images():
    """Test preserving 16-bit pixel values across integer input modes."""
    payloads = []
    with Image.new(mode="I", size=(2, 1)) as image:
        image.putdata([1000, 30000])
        payload = BytesIO()
        image.save(payload, "TIFF")
        payloads.append(payload)
    with Image.frombytes("I;16B", (2, 1), pack(">HH", 1000, 30000)) as image:
        payload = BytesIO()
        image.save(payload, "TIFF")
        payloads.append(payload)

    for payload in payloads:
        payload.seek(0)
        png = to_png(payload)
        with Image.open(png) as converted:
            assert converted.getpixel((0, 0)) == 1000
            assert converted.getpixel((1, 0)) == 30000


def test_to_pdf(tiff):
    """Test converting to PDF."""
    payload = to_pdf(tiff).read()
    assert payload.startswith(b"%PDF-1.4")
    assert len(PdfReader(BytesIO(payload)).pages) == 1

    stream = BytesIO(tiff.read_bytes())
    stream.seek(0, 2)
    assert to_pdf(stream).read().startswith(b"%PDF-1.4")


@pytest.mark.parametrize(
    ("mode", "color", "save_options"),
    [
        ("RGBA", (0, 0, 0, 0), {}),
        ("LA", (0, 0), {}),
        ("P", 0, {"transparency": 0}),
    ],
)
def test_to_pdf_composites_transparency(mode, color, save_options):
    """Test compositing transparent images onto white before saving PDF."""
    payload = BytesIO()
    with Image.new(mode=mode, size=(25, 25), color=color) as image:
        image.save(payload, "PNG", **save_options)
    payload.seek(0)

    pdf = to_pdf(payload).read()
    image_payload = PdfReader(BytesIO(pdf)).pages[0].images[0].data
    assert image_payload is not None
    with Image.open(BytesIO(image_payload)) as embedded:
        pixel = embedded.convert("RGB").getpixel((0, 0))
    assert isinstance(pixel, tuple)
    assert min(pixel) >= 250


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
