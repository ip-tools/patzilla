(feature-print)=

# Printing room

The **Printing room** renders PatZilla pages as print views and PDF documents
using Playwright with headless Chromium.

## Print view

Append `mode=print` to a navigator URL to open the print-friendly page in a
browser. For example, this direct document view opens in print mode:

```text
http://localhost:6543/navigator/view/pn/EP0666667A2?mode=print
```

The print view omits interactive workspace controls and exposes a readiness
marker once asynchronous search results and fonts have finished rendering.

## Server-side PDF

Use the navigator endpoint with `pdf=true` to render the print view in Chromium
and return the resulting PDF:

```text
http://localhost:6543/navigator/?query=pn%3DEP666666&pdf=true
```

For example, save the response to a file:

```bash
curl --fail --output patzilla.pdf \
  'http://localhost:6543/navigator/?query=pn%3DEP666666&pdf=true'
```

The endpoint replaces `pdf=true` with `mode=print` internally, waits for the
print readiness marker, and returns `application/pdf`. Sample Makefile targets
are `make pdf-EP666666` and `make pdf-mammut`.

If Chromium is unavailable, the endpoint returns `503 Service Unavailable` with
installation instructions.

## Image conversion

PatZilla converts image resources to PDF documents and PNG images with Pillow.
The conversion accepts byte streams, local file paths, and HTTP(S) URLs.

Convert an image resource to PDF and PNG:

```python
from patzilla.util.image.convert import to_pdf, to_png

pdf_payload = to_pdf("drawing.tiff").read()
png_stream = to_png("drawing.tiff")
resized_stream = to_png("drawing.tiff", width=1024, height=1024)
```

When both `width` and `height` are given, `to_png()` converts the image to
grayscale and scales it down to fit within the requested dimensions.

## PDF image extraction

PatZilla extracts embedded images from PDF documents with `pypdf` and Pillow.
`pdf_extract_image()` returns the first embedded image it finds in the requested
format (`tiff` by default), or `None` when the document contains no usable
image or extraction fails. Extraction failures are logged. JBIG2-encoded
images require the `jbig2dec` program (`apt install jbig2dec` or
`brew install jbig2dec`).

Extract embedded images from a PDF document:

```python
from patzilla.util.image.convert import pdf_extract_image

with open("document.pdf", "rb") as stream:
    pdf_payload = stream.read()

tiff_payload = pdf_extract_image(pdf_payload)
png_payload = pdf_extract_image(pdf_payload, format="png")
```

## Browser setup

The server-side renderer needs a Chromium-compatible browser:

```bash
playwright install --with-deps chromium
```

Set `PATZILLA_CHROMIUM_EXECUTABLE` to use an existing Chromium installation.
See {ref}`install-minimum-requirements` for package and container details.

## Related pages

- {ref}`feature-export` for report and document bundle exports.
- {ref}`feature-document-view` for document view routes.
