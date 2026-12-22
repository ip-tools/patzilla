# -*- coding: utf-8 -*-
# (c) 2022 Andreas Motl <andreas.motl@ip-tools.org>
from unittest import mock

import pytest

from patzilla.util.render import pdf


def mock_playwright(monkeypatch):
    """Provide a fake Playwright stack and return its browser and page."""
    playwright = mock.MagicMock()
    browser = playwright.chromium.launch.return_value
    page = browser.new_page.return_value
    page.pdf.return_value = b"%PDF-1.7"

    manager = mock.MagicMock()
    manager.__enter__.return_value = playwright
    monkeypatch.setattr(pdf, "sync_playwright", mock.Mock(return_value=manager))

    return playwright, browser, page


@pytest.mark.parametrize(
    "url,expected",
    [
        ("http://example.org/navigator?query=pn=EP1&mode=print", True),
        ("http://example.org/navigator?query=pn=EP1&mode=print&mode=print", True),
        ("http://example.org/navigator?query=pn=EP1&mode=liveview&mode=print", True),
        ("http://example.org/navigator?query=pn=EP1&mode=liveview", False),
        ("http://example.org/navigator?query=pn=EP1&mode=print&mode=liveview", False),
        ("http://example.org/navigator?query=pn=EP1&mode=print&mode=", False),
        ("http://patentview.example.org/navigator?query=pn=EP1&mode=print", False),
        ("data:text/html,<h1>PatZilla</h1>", False),
    ],
)
def test_is_print_url(url, expected):
    """Only navigator print URLs wait for the frontend readiness marker."""
    assert pdf._is_print_url(url) is expected


def test_is_print_url_uses_opaque_mode_override():
    """Opaque parameters override query mode values in both directions."""
    from urllib.parse import urlencode
    from patzilla.navigator.opaquelinks import create_signer

    signer = create_signer()
    liveview_token = signer.sign({"mode": "liveview"})
    print_token = signer.sign({"mode": "print"})
    other_token = signer.sign({"foo": "bar"})

    def url(host, **params):
        return f"http://{host}/navigator?{urlencode(params)}"

    assert pdf._is_print_url(url("example.org", mode="print", op=liveview_token)) is False
    assert pdf._is_print_url(url("example.org", mode="liveview", op=print_token)) is True
    assert pdf._is_print_url(url("example.org", mode="print", op=other_token)) is True
    assert pdf._is_print_url(url("patentview.example.org", mode="print", op=print_token)) is False


def test_render_pdf_uses_chromium_print_media(monkeypatch):
    """The renderer waits for the page, switches to print media, and returns A4."""
    _, browser, page = mock_playwright(monkeypatch)
    renderer = pdf.ChromiumPdfRenderer(executable_path="/usr/bin/chromium", timeout=12)
    url = "http://example.org/navigator?query=pn=EP1&mode=print"

    assert renderer.render(url) == b"%PDF-1.7"

    launch_options = browser.new_page.call_args
    assert launch_options.kwargs["viewport"] == {"width": 1024, "height": 768}
    assert page.goto.call_args == mock.call(url, wait_until="load", timeout=12000)
    page.wait_for_function.assert_called_once()
    assert page.wait_for_function.call_args.kwargs["timeout"] == 12000
    page.evaluate.assert_called_once()
    assert page.wait_for_load_state.call_args == mock.call("networkidle", timeout=12000)
    assert page.emulate_media.call_args == mock.call(media="print")

    pdf_options = page.pdf.call_args.kwargs
    assert pdf_options["format"] == "A4"
    assert pdf_options["print_background"] is True
    assert set(pdf_options["margin"].values()) == {"0.3cm"}
    browser.close.assert_called_once_with()


def test_render_pdf_uses_discovered_executable(monkeypatch):
    """An explicitly discovered browser is passed to Playwright."""
    playwright, _, page = mock_playwright(monkeypatch)
    renderer = pdf.ChromiumPdfRenderer(executable_path="/opt/chrome")

    renderer.render("http://example.org/")

    launch_options = playwright.chromium.launch.call_args.kwargs
    assert launch_options["executable_path"] == "/opt/chrome"
    assert launch_options["headless"] is True
    assert "--disable-dev-shm-usage" in launch_options["args"]
    page.wait_for_function.assert_not_called()


def test_render_pdf_reports_print_readiness_timeout(monkeypatch):
    """A print page that never becomes ready must not produce a partial PDF."""
    _, browser, page = mock_playwright(monkeypatch)
    page.wait_for_function.side_effect = pdf.PlaywrightTimeoutError("still loading")
    renderer = pdf.ChromiumPdfRenderer(executable_path="/usr/bin/chromium")

    with pytest.raises(pdf.PdfRendererError) as ex:
        renderer.render("http://example.org/navigator?query=pn=EP1&mode=print")

    assert "did not finish rendering" in str(ex.value)
    page.pdf.assert_not_called()
    browser.close.assert_called_once_with()


def test_render_pdf_reports_print_page_error(monkeypatch):
    """An explicit error state from the print page aborts rendering."""
    _, browser, page = mock_playwright(monkeypatch)
    page.evaluate.return_value = "error"
    renderer = pdf.ChromiumPdfRenderer(executable_path="/usr/bin/chromium")

    with pytest.raises(pdf.PdfRendererError) as ex:
        renderer.render("http://example.org/navigator?query=pn=EP1&mode=print")

    assert "reported a rendering error" in str(ex.value)
    page.pdf.assert_not_called()
    browser.close.assert_called_once_with()


def test_render_pdf_renders_when_network_stays_busy(monkeypatch):
    """A long-running request must not discard an otherwise rendered page."""
    _, _, page = mock_playwright(monkeypatch)
    page.wait_for_load_state.side_effect = pdf.PlaywrightTimeoutError("network busy")
    renderer = pdf.ChromiumPdfRenderer(executable_path="/usr/bin/chromium")

    assert renderer.render("http://example.org/") == b"%PDF-1.7"
    page.pdf.assert_called_once()


def test_launch_options_enable_sandbox_by_default(monkeypatch):
    """Keep Chromium's sandbox enabled for regular non-root installations."""
    monkeypatch.setattr(pdf, "_running_as_root", lambda: False)
    monkeypatch.delenv("PATZILLA_PDF_NO_SANDBOX", raising=False)
    options = pdf.ChromiumPdfRenderer(executable_path="/usr/bin/chromium")._launch_options()

    assert options["chromium_sandbox"] is True
    assert "--no-sandbox" not in options["args"]


def test_launch_options_disable_sandbox_for_root(monkeypatch):
    """Chromium cannot use its sandbox when the application runs as root."""
    monkeypatch.setattr(pdf, "_running_as_root", lambda: True)
    options = pdf.ChromiumPdfRenderer(executable_path="/usr/bin/chromium")._launch_options()

    assert options["executable_path"] == "/usr/bin/chromium"
    assert options["chromium_sandbox"] is False
    assert "--no-sandbox" in options["args"]


def test_launch_options_disable_sandbox_by_environment(monkeypatch):
    """Operators can opt out of the sandbox for constrained containers."""
    monkeypatch.setattr(pdf, "_running_as_root", lambda: False)
    monkeypatch.setenv("PATZILLA_PDF_NO_SANDBOX", "yes")
    options = pdf.ChromiumPdfRenderer(executable_path="/usr/bin/chromium")._launch_options()

    assert options["chromium_sandbox"] is False
    assert "--no-sandbox" in options["args"]


def test_render_pdf_reports_missing_browser(monkeypatch):
    """A missing browser produces an actionable error instead of a traceback."""
    playwright, _, _ = mock_playwright(monkeypatch)
    playwright.chromium.launch.side_effect = pdf.PlaywrightError(
        "Executable doesn't exist at /tmp/chromium"
    )
    renderer = pdf.ChromiumPdfRenderer()

    with pytest.raises(pdf.PdfRendererUnavailable) as ex:
        renderer.render("http://example.org/")

    assert "playwright install" in str(ex.value)
    assert "PATZILLA_CHROMIUM_EXECUTABLE" in str(ex.value)


def test_render_pdf_wraps_playwright_errors(monkeypatch):
    """Other browser failures are reported as renderer errors and clean up."""
    _, browser, page = mock_playwright(monkeypatch)
    page.goto.side_effect = pdf.PlaywrightError("navigation failed")
    renderer = pdf.ChromiumPdfRenderer(executable_path="/usr/bin/chromium")

    with pytest.raises(pdf.PdfRendererError) as ex:
        renderer.render("http://example.org/")

    assert "navigation failed" in str(ex.value)
    browser.close.assert_called_once_with()


def test_discover_chromium_executable_prefers_environment(monkeypatch):
    """The explicit environment setting wins over programs from PATH."""
    monkeypatch.setenv("PATZILLA_CHROMIUM_EXECUTABLE", "custom-chrome")
    monkeypatch.setattr(
        pdf.shutil,
        "which",
        lambda command: "/usr/local/bin/custom-chrome" if command == "custom-chrome" else "/usr/bin/chromium",
    )

    assert pdf.discover_chromium_executable() == "/usr/local/bin/custom-chrome"


def test_discover_chromium_executable_from_path(monkeypatch):
    """Discover a Chromium program from PATH."""
    monkeypatch.delenv("PATZILLA_CHROMIUM_EXECUTABLE", raising=False)
    monkeypatch.setattr(
        pdf.shutil,
        "which",
        lambda command: "/usr/bin/chromium" if command == "chromium" else None,
    )

    assert pdf.discover_chromium_executable() == "/usr/bin/chromium"


def test_discover_chromium_executable_from_application_bundle(monkeypatch):
    """Discover a browser installed as a macOS application bundle."""
    monkeypatch.delenv("PATZILLA_CHROMIUM_EXECUTABLE", raising=False)
    monkeypatch.setattr(pdf.shutil, "which", lambda command: None)
    monkeypatch.setattr(pdf, "CHROMIUM_APP_PATHS", ("/Applications/Chromium.app/Contents/MacOS/Chromium",))
    monkeypatch.setattr(pdf.os.path, "isfile", lambda path: True)

    assert pdf.discover_chromium_executable() == "/Applications/Chromium.app/Contents/MacOS/Chromium"


def test_discover_chromium_executable_without_browser(monkeypatch):
    """Fall back to Playwright's managed browser when nothing is installed."""
    monkeypatch.delenv("PATZILLA_CHROMIUM_EXECUTABLE", raising=False)
    monkeypatch.setattr(pdf.shutil, "which", lambda command: None)
    monkeypatch.setattr(pdf, "CHROMIUM_APP_PATHS", ())
    monkeypatch.setattr(pdf.os.path, "isfile", lambda path: False)

    assert pdf.discover_chromium_executable() is None


def test_render_pdf_uses_default_renderer(monkeypatch):
    """The convenience function delegates to a default renderer."""
    renderer = mock.Mock()
    renderer.render.return_value = b"%PDF"
    factory = mock.Mock(return_value=renderer)
    monkeypatch.setattr(pdf, "ChromiumPdfRenderer", factory)

    assert pdf.render_pdf("http://example.org/") == b"%PDF"
    factory.assert_called_once_with()
    renderer.render.assert_called_once_with("http://example.org/")


@pytest.mark.slow
def test_render_pdf_with_chromium(tmp_path, monkeypatch):
    """Render a real PDF when a Chromium browser is available."""
    # CI runners and containers often cannot provide Chromium's sandbox.
    monkeypatch.setenv("PATZILLA_PDF_NO_SANDBOX", "1")

    page_path = tmp_path / "page.html"
    page_path.write_text(
        "<h1>PatZilla</h1>"
        "<script>document.documentElement.dataset.pdfState = 'ready';</script>"
    )

    try:
        output = pdf.render_pdf(page_path.as_uri() + "?mode=print")
    except pdf.PdfRendererUnavailable as ex:
        pytest.skip(str(ex))

    assert output.startswith(b"%PDF")
    assert len(output) > 100
