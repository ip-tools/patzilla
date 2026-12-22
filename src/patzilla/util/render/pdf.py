# -*- coding: utf-8 -*-
# (c) 2014-2026 Andreas Motl, Elmyra UG
"""
Render PatZilla pages to PDF using headless Chromium.

The print-to-PDF export used to shell out to PhantomJS. PhantomJS is archived
upstream, and Debian stopped shipping it in 2020. The renderer therefore uses
Playwright, which is already available through ``espacenet-cli``, but promotes
it to a direct dependency. The Chromium browser binary still needs to be
installed separately, for example with ``playwright install chromium``.
"""
import logging
import os
import shutil
from typing import Any, Optional
from urllib.parse import parse_qs, urlsplit

from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import TimeoutError as PlaywrightTimeoutError
from playwright.sync_api import sync_playwright

log = logging.getLogger(__name__)

# Prefer a browser from the environment or PATH, but fall back to the browser
# managed by Playwright when none of these candidates is available.
CHROMIUM_PROGRAMS = (
    "chromium",
    "chromium-browser",
    "google-chrome",
    "google-chrome-stable",
)
CHROMIUM_APP_PATHS = (
    "/Applications/Chromium.app/Contents/MacOS/Chromium",
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
)
INSTALL_HINT = (
    "PDF rendering requires Chromium. Install it with "
    "`playwright install --with-deps chromium`, or set "
    "`PATZILLA_CHROMIUM_EXECUTABLE` to a Chromium-compatible browser."
)


class PdfRendererError(RuntimeError):
    """Raised when the PDF renderer fails."""


class PdfRendererUnavailable(PdfRendererError):
    """Raised when no Chromium browser is available for PDF rendering."""


def discover_chromium_executable() -> Optional[str]:
    """
    Locate a Chromium-compatible browser.

    The ``PATZILLA_CHROMIUM_EXECUTABLE`` environment variable takes precedence,
    followed by common browser program names and macOS application bundles.
    When nothing is found, return ``None`` so Playwright can use its own
    browser installation.
    """
    configured = os.environ.get("PATZILLA_CHROMIUM_EXECUTABLE", "").strip()
    if configured:
        return shutil.which(configured) or configured

    for program in CHROMIUM_PROGRAMS:
        executable = shutil.which(program)
        if executable:
            return executable

    for executable in CHROMIUM_APP_PATHS:
        if os.path.isfile(executable):
            return executable

    return None


_MISSING = object()


def _opaque_mode(query: dict[str, list[str]]) -> Any:
    """Return an opaque-link mode override when the token is valid."""
    tokens = query.get("op", [])
    if not tokens:
        return _MISSING

    # Resolve opaque parameters through the same signer as the navigator page.
    from patzilla.navigator.opaquelinks import create_signer, decode_opaque_parameters

    opaque = decode_opaque_parameters(create_signer(), tokens[-1])
    return opaque.data.get("mode", _MISSING)


def _is_print_url(url: str) -> bool:
    """Signal whether the page's effective navigator mode is print."""
    parsed = urlsplit(url)
    hostname = parsed.hostname or ""

    # Viewer hosts force liveview mode in the navigator settings, even when the
    # incoming URL asks for print. Do not wait for a marker they cannot set.
    if any(marker in hostname for marker in ("patentview", "viewer", "patview")):
        return False

    # Starlette and the frontend use the last repeated query parameter, while
    # opaque parameters override query parameters in the navigator settings.
    query = parse_qs(parsed.query, keep_blank_values=True)
    modes = query.get("mode", [])
    mode = modes[-1] if modes else _MISSING
    opaque_mode = _opaque_mode(query)
    if opaque_mode is not _MISSING:
        mode = opaque_mode

    return mode == "print"


def _running_as_root() -> bool:
    """Signal whether Chromium has to disable its sandbox."""
    return hasattr(os, "geteuid") and os.geteuid() == 0


def _environment_flag(name: str) -> bool:
    """Read a boolean flag from the environment."""
    return os.environ.get(name, "").strip().lower() in {"1", "true", "yes", "on"}


class ChromiumPdfRenderer:
    """
    Render a URL to PDF with Playwright and a Chromium browser.

    The renderer waits for the page load and the network to settle, switches to
    print media, and uses the A4 page geometry and margins of the former
    PhantomJS setup.
    """

    def __init__(self, executable_path: Optional[str] = None, timeout: float = 30.0):
        """
        :param executable_path: Explicit browser path. When omitted, discover a
            system browser, or let Playwright use its managed browser.
        :param timeout: Maximum time in seconds to load a page.
        """
        self.executable_path = executable_path or discover_chromium_executable()
        self.timeout = timeout

    def _launch_options(self) -> dict[str, Any]:
        """Build Chromium launch options for local and container environments."""
        options: dict[str, Any] = {"headless": True, "args": ["--disable-dev-shm-usage"]}

        if self.executable_path:
            options["executable_path"] = self.executable_path

        # Playwright disables the Chromium sandbox by default. Keep it enabled,
        # unless running as root or explicitly disabled for constrained hosts.
        sandbox_disabled = _running_as_root() or _environment_flag("PATZILLA_PDF_NO_SANDBOX")
        options["chromium_sandbox"] = not sandbox_disabled
        if sandbox_disabled:
            options["args"].append("--no-sandbox")

        return options

    def render(self, url: str) -> bytes:
        """
        Render ``url`` and return the PDF document.

        :raises PdfRendererUnavailable: When no Chromium browser is installed.
        :raises PdfRendererError: When loading or printing the page fails.
        """
        log.info("Rendering PDF with Chromium: %s", url)

        try:
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch(**self._launch_options())
                try:
                    page = browser.new_page(viewport={"width": 1024, "height": 768})
                    page.goto(url, wait_until="load", timeout=self.timeout * 1000)

                    # The navigator signals when asynchronous search results are
                    # rendered. Waiting only for network idle can capture an
                    # empty result section before the next request starts.
                    if _is_print_url(url):
                        try:
                            page.wait_for_function(
                                "() => ['ready', 'error'].includes(document.documentElement.dataset.pdfState)",
                                timeout=self.timeout * 1000,
                            )
                        except PlaywrightTimeoutError as ex:
                            raise PdfRendererError(
                                "The print page did not finish rendering within {0} seconds: {1}".format(
                                    self.timeout, url
                                )
                            ) from ex

                        if page.evaluate("() => document.documentElement.dataset.pdfState") == "error":
                            raise PdfRendererError("The print page reported a rendering error: {0}".format(url))

                    # Wait for remaining assets, but still print when a
                    # long-running request prevents the network from becoming
                    # fully idle.
                    try:
                        page.wait_for_load_state("networkidle", timeout=self.timeout * 1000)
                    except PlaywrightTimeoutError:
                        log.warning("Network did not become idle, rendering PDF anyway: %s", url)

                    page.emulate_media(media="print")
                    return page.pdf(
                        format="A4",
                        print_background=True,
                        margin={"top": "0.3cm", "right": "0.3cm", "bottom": "0.3cm", "left": "0.3cm"},
                    )
                finally:
                    browser.close()
        except PlaywrightError as ex:
            if "Executable doesn't exist" in str(ex):
                raise PdfRendererUnavailable(INSTALL_HINT) from ex
            raise PdfRendererError("Could not render PDF from {0}: {1}".format(url, ex)) from ex


def render_pdf(url: str) -> bytes:
    """Render a URL to PDF using the default Chromium renderer."""
    return ChromiumPdfRenderer().render(url)
