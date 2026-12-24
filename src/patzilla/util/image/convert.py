# -*- coding: utf-8 -*-
# (c) 2011-2022 Andreas Motl <andreas.motl@ip-tools.org>
from dataclasses import dataclass
from pathlib import Path

import PIL.Image
import requests
from pypdf import PdfReader, PdfWriter
import logging
import datetime
import io
from six import BytesIO
from patzilla.util.config import to_list

logger = logging.getLogger(__name__)

# Timeout for HTTP requests.
DEFAULT_TIMEOUT = 5.0


def _load_media_payload(resource):
    """Acquire image payload from a stream, path, or URL."""
    if hasattr(resource, "read"):
        try:
            resource.seek(0)
        except (AttributeError, OSError, ValueError):
            pass
        return resource.read()

    if isinstance(resource, (str, Path)):
        path = Path(resource)
        is_url = str(resource).startswith(("http://", "https://"))

        try:
            path_exists = path.exists()
        except OSError:
            if not is_url:
                raise
            path_exists = False

        if path_exists:
            return path.read_bytes()

        if is_url:
            return requests.get(resource, timeout=DEFAULT_TIMEOUT).content

    raise ValueError("Unable to acquire resource for media conversion. type={}".format(type(resource)))


def to_png(tiff, width=None, height=None):
    """
    Convert image to PNG format with optional resizing.

    :param tiff: A stream buffer object like BytesIO
    :param width: The width of the image in pixels (optional)
    :param height: The height of the image in pixels (optional)
    :return: A BytesIO object instance containing image data
    """
    image = PIL.Image.open(BytesIO(_load_media_payload(tiff)))

    if width and height:
        # Convert image to grayscale
        image = image.convert('L')
        # Resize image
        image.thumbnail((width, height), PIL.Image.Resampling.LANCZOS)
    elif image.mode == "I" or image.mode in ("I;16B", "I;16L"):
        # Preserve 16-bit integer pixel values across Pillow versions.
        image = image.convert('I').convert('I;16')
    elif image.mode not in ("1", "L", "LA", "P", "RGB", "RGBA", "I;16"):
        # PNG cannot encode modes such as CMYK or YCbCr directly.
        image = image.convert('RGB')

    # Save image into a stream buffer
    png = BytesIO()
    image.save(png, 'PNG')
    # Readers should start reading at the beginning of the stream
    png.seek(0)
    return png


def to_pdf(resource):
    """Convert input image to PDF, optionally downloading it."""
    with PIL.Image.open(BytesIO(_load_media_payload(resource))) as image:
        if image.mode in ("RGBA", "LA", "PA") or "transparency" in image.info:
            # Composite transparent pixels onto white, matching the former -flatten behavior.
            rgba = image.convert('RGBA')
            background = PIL.Image.new('RGB', rgba.size, (255, 255, 255))
            background.paste(rgba, mask=rgba.getchannel('A'))
            flattened = background
        else:
            flattened = image.convert('RGB')
        pdf = BytesIO()
        flattened.save(pdf, 'PDF', resolution=300.0)
        pdf.seek(0)
        return pdf


def png_resize(png_payload, width):

    from PIL import Image

    image = Image.open(png_payload).convert('RGB')

    image_width = image.size[0]
    image_height = image.size[1]

    #aspect = float(image_width) / float(image_height)
    #print "aspect:", aspect

    scale_factor = float(image_width) / float(width)
    #print "scale_factor:", scale_factor

    #size = (int(width), int(image_height * aspect))
    size = (int(width), int(image_height / scale_factor))
    #print "size:", size
    print("Resizing image from %s to %s" % (image.size, size))

    image.thumbnail(size, resample=PIL.Image.Resampling.LANCZOS)
    #image.resize(size, Image.ANTIALIAS)
    #print "thumbnail done"

    png = io.BytesIO()
    image.save(png, 'PNG')
    #print "image saved to memory"

    png_payload_resized = png.getvalue()
    #print "got payload"

    return png_payload_resized


def pdf_join(pages, use_filenames=False):
    """Concatenate PDF documents into one PDF payload."""
    writer = PdfWriter()
    for page in pages:
        source = page if use_filenames else BytesIO(page)
        reader = PdfReader(source)
        for reader_page in reader.pages:
            writer.add_page(reader_page)

    output = BytesIO()
    writer.write(output)
    return output.getvalue()


@dataclass
class PdfMetadata:
    """Document information and bookmark entries for a PDF document."""

    info: dict[str, str]
    bookmarks: list[tuple[str, int]]


def pdf_set_metadata(pdf_payload, metadata: PdfMetadata):
    """Apply document information and bookmarks to a PDF payload."""
    reader = PdfReader(BytesIO(pdf_payload))
    writer = PdfWriter()
    for page in reader.pages:
        writer.add_page(page)
    writer.add_metadata(metadata.info)
    for title, page_index in metadata.bookmarks:
        writer.add_outline_item(title=title, page_number=page_index)

    output = BytesIO()
    writer.write(output)
    return output.getvalue()


def pdf_make_metadata(title, producer, page_sections=None):
    """Build document information and bookmark definitions for a PDF document."""
    page_sections = to_list(page_sections) if page_sections else []

    info: dict[str, str] = {
        "/Title": title,
        "/Producer": producer,
        "/Creator": "",
        "/CreationDate": pdf_now(),
    }

    bookmarks: list[tuple[str, int]] = []
    for page_section in page_sections:
        name = page_section['@name']
        start_page = int(page_section['@start-page']) - 1
        bookmark_title = 'Search-report' if name == 'SEARCH_REPORT' else name.title()
        bookmarks.append((bookmark_title, start_page))

    return PdfMetadata(info=info, bookmarks=bookmarks)


def pdf_now():
    # D:20150220033046+01'00'
    now = datetime.datetime.now().strftime("D:%Y%m%d%H%M%S+01'00'")
    return now


def _encode_image(image, image_format):
    """Encode an image in a color mode supported by the target format."""
    if image_format == "PNG" and image.mode == "CMYK":
        # PNG has no CMYK color mode.
        image = image.convert("RGB")
    elif image_format == "JPEG" and image.mode in ("P", "RGBA", "LA", "PA"):
        # JPEG has no alpha channel; flatten transparency onto white.
        if image.mode == "P" and "transparency" not in image.info:
            image = image.convert("RGB")
        else:
            rgba = image.convert("RGBA")
            background = PIL.Image.new("RGB", rgba.size, (255, 255, 255))
            background.paste(rgba, mask=rgba.getchannel("A"))
            image = background

    output = BytesIO()
    image.save(output, format=image_format)
    return output.getvalue()


def pdf_extract_image(pdf_payload, format="tiff"):
    """
    Extract the first embedded image from a PDF using pypdf and Pillow.

    :param pdf_payload: PDF document payload as bytes.
    :param format: Target image format such as ``tiff``, ``png``, or ``jpeg``.
    :return: Encoded image bytes, or ``None`` when the document contains no
        usable image or extraction fails. Failures are logged.
    """
    image_format = {
        "jpg": "JPEG",
        "jpeg": "JPEG",
        "tif": "TIFF",
        "tiff": "TIFF",
        "png": "PNG",
    }.get(format.lower(), format.upper())

    try:
        reader = PdfReader(BytesIO(pdf_payload))
        for page in reader.pages:
            for image_file in page.images:
                image_payload = image_file.data
                if image_payload is None:
                    continue

                with PIL.Image.open(BytesIO(image_payload)) as image:
                    return _encode_image(image, image_format)
    except Exception as ex:
        logger.warning("Unable to extract image from PDF: %s", ex, exc_info=True)

    return None
