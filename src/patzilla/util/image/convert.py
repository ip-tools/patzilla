# -*- coding: utf-8 -*-
# (c) 2011-2022 Andreas Motl <andreas.motl@ip-tools.org>
import os
import shutil
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Union

import PIL.Image
import requests
import where
from pypdf import PdfReader, PdfWriter
import logging
import datetime
import io
from six import BytesIO
from tempfile import NamedTemporaryFile
from patzilla.util.config import to_list
from patzilla.util.python.decorators import memoize
from patzilla.util.python.system import run_command, find_program_candidate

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


def pdf_extract_image(pdf_payload, format="tiff"):  # pragma: nocover
    """
    pdfimages is an open-source command-line utility for extracting images from PDF files.

    Example: The command `pdfimages -tiff 2.pdf out` produces the output file `out-000.tif`.

    - https://en.wikipedia.org/wiki/Pdfimages
    - https://manpages.debian.org/testing/poppler-utils/pdfimages.1.en.html
    - https://gitlab.freedesktop.org/poppler/poppler/-/blob/master/utils/pdfimages.cc
    """

    # Discover workhorse program.
    pdfimages = find_pdfimages()
    if not pdfimages:
        message = 'Could not find program "pdfimages", please install it'
        logger.error(message)
        raise AssertionError(message)

    # Setup input and output files and directories.
    infile = NamedTemporaryFile(suffix=".pdf", delete=False)
    infile.write(pdf_payload)
    infile.flush()

    outdir = tempfile.mkdtemp()
    outfile_effective = os.path.join(outdir, "out-000.tif")
    outfile_basefile = os.path.join(outdir, "out")

    # Extract image from PDF by shelling out.
    tiff_payload = None
    command = "{pdfimages} -{format} {infile} {outname}".format(
        pdfimages=pdfimages, format=format, infile=infile.name, outname=outfile_basefile)
    try:
        run_command(command)
        with open(outfile_effective, "rb") as f:
            tiff_payload = f.read()

    except Exception:
        logger.exception('pdfimages: Command "{}" failed'.format(command))

    finally:
        try:
            infile.close()
        except Exception as ex:
            logger.warning('pdfimages: Unable to delete temporary file "%s": %s', infile.name, ex)
        try:
            shutil.rmtree(outdir)
        except Exception as ex:
            logger.warning('pdfimages: Unable to delete temporary directory "%s": %s', outdir, ex)

    return tiff_payload


@memoize
def find_pdfimages() -> Union[str, None]:
    return find_program_candidate(where.where('pdfimages'))
