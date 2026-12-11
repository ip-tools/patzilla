# -*- coding: utf-8 -*-
# (c) 2026 Andreas Motl <andreas.motl@ip-tools.org>
"""
Download full patent PDF documents from USPTO PPUBS.

PPUBS can deliver complete PDF documents through::

    https://ppubs.uspto.gov/api/pdf/downloadPdf/US-12776232-B2?source=USPAT&requestToken=...

The ``requestToken`` is a session token issued by the PPUBS session endpoint.
This module obtains and caches that token, builds document identifiers, and
downloads PDFs with conservative rate limiting.
"""
import logging
import threading
import time
import typing as t
from urllib.parse import quote

import requests

from patzilla.util.numbers.common import split_patent_number

logger = logging.getLogger(__name__)

PPUBS_BASE_URL = "https://ppubs.uspto.gov"
PPUBS_API_URL = PPUBS_BASE_URL + "/api"
PPUBS_SESSION_URL = PPUBS_API_URL + "/users/me/session"
PPUBS_PDF_URL = PPUBS_API_URL + "/pdf/downloadPdf/{document_id}?source={source}&requestToken={token}"

PPUBS_SOURCE_GRANT = "USPAT"
PPUBS_SOURCE_APPLICATION = "US-PGPUB"

PPUBS_USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36"
)

DEFAULT_TIMEOUT = 10.0
DEFAULT_TOKEN_TTL = 25 * 60
DEFAULT_REQUEST_INTERVAL = 1.5
DEFAULT_RATE_LIMIT_BACKOFF = 5.0


class PpubsException(Exception):
    """Base exception for PPUBS document downloads."""


class PpubsSessionError(PpubsException):
    """Unable to create or refresh a PPUBS session token."""


class PpubsRateLimitError(PpubsException):
    """PPUBS kept rejecting requests with HTTP 429."""


def build_pdf_url(document_id: str, source: str, token: str) -> str:
    """Build a direct PPUBS PDF URL for a document identifier."""
    return PPUBS_PDF_URL.format(
        document_id=document_id,
        source=source,
        token=quote(token, safe=""),
    )


def add_url_parameter(url: str, name: str, value: str) -> str:
    """Append a query parameter to an URL."""
    separator = "&" if "?" in url else "?"
    return "{}{}{}={}".format(url, separator, name, value)


def document_candidates(document_number: str) -> t.List[t.Tuple[str, str]]:
    """
    Compute PPUBS source and document identifier candidates for a document number.

    Grants use the ``USPAT`` collection and application publications use
    ``US-PGPUB``. PPUBS requires a kind code in the identifier, so sensible
    defaults are provided when the input number does not carry one.
    """
    document = split_patent_number(document_number)
    if not document or document.get("country") != "US":
        return []

    number = document.get("number")
    kind = document.get("kind")
    if not number:
        return []

    # Pre-grant application publications.
    if len(number) >= 11 and number.startswith("20"):
        kinds = [kind] if kind else ["A1"]
        return [(PPUBS_SOURCE_APPLICATION, "US-{}-{}".format(number, code)) for code in kinds]

    # Granted patents, including utility, design, plant, and reissue patents.
    if kind:
        kinds = [kind]
    elif number.startswith("D"):
        kinds = ["S"]
    elif number.startswith("PP"):
        kinds = ["P2", "P3", "P1"]
    elif number.startswith("RE"):
        kinds = ["E"]
    elif number.startswith("H"):
        kinds = ["H"]
    else:
        kinds = ["B2", "B1", "B"]

    return [(PPUBS_SOURCE_GRANT, "US-{}-{}".format(number, code)) for code in kinds]


class PpubsSession:
    """
    Manage a PPUBS session token and download full PDF documents.

    The session token is cached and refreshed lazily. PDF requests are
    serialized and throttled, because PPUBS responds with HTTP 429 when
    clients issue requests too quickly.
    """

    def __init__(
        self,
        http: t.Optional[requests.Session] = None,
        clock: t.Optional[t.Callable[[], float]] = None,
        sleep: t.Optional[t.Callable[[float], None]] = None,
        token_ttl: float = DEFAULT_TOKEN_TTL,
        request_interval: float = DEFAULT_REQUEST_INTERVAL,
    ):
        """Initialize the session and HTTP request settings."""
        self.http = http or requests.Session()
        self.clock = clock or time.monotonic
        self.sleep = sleep or time.sleep
        self.token_ttl = token_ttl
        self.request_interval = request_interval

        self._lock = threading.RLock()
        self._token = None
        self._token_time = 0.0
        self._case_id = None
        self._last_request = None

        if hasattr(self.http, "headers"):
            self.http.headers.update({
                "User-Agent": PPUBS_USER_AGENT,
                "Accept": "application/json, text/plain, */*",
                "Referer": PPUBS_BASE_URL + "/pubwebapp/",
                "Origin": PPUBS_BASE_URL,
            })

    def get_session(self, refresh: bool = False) -> t.Tuple[str, t.Optional[int]]:
        """
        Return the cached PPUBS access token and case identifier.

        The case identifier is required by the search API, and is handed out
        together with the token when creating an anonymous session.
        """
        with self._lock:
            now = self.clock()
            if not refresh and self._token and (now - self._token_time) < self.token_ttl:
                return self._token, self._case_id

            response = self.http.post(PPUBS_SESSION_URL, data="-1", timeout=DEFAULT_TIMEOUT)
            response.raise_for_status()
            token = response.headers.get("x-access-token")
            if not token:
                raise PpubsSessionError("PPUBS did not return an x-access-token header")

            self._token = token
            self._token_time = now
            self._case_id = self._parse_case_id(response)
            return self._token, self._case_id

    def get_token(self, refresh: bool = False) -> str:
        """Return a cached PPUBS session token, creating a new one when needed."""
        return self.get_session(refresh=refresh)[0]

    @staticmethod
    def _parse_case_id(response: requests.Response) -> t.Optional[int]:
        """Read the case identifier from a PPUBS session response."""
        get_json = getattr(response, "json", None)
        if not callable(get_json):
            return None
        try:
            payload = get_json()
        except ValueError:
            return None
        user_case = payload.get("userCase") if isinstance(payload, dict) else None
        if not isinstance(user_case, dict):
            return None
        return user_case.get("caseId")

    def request(self, method: str, path: str, authorize: bool = False, **kwargs) -> requests.Response:
        """
        Issue an authenticated request, renewing the session when it expired.

        :param authorize: Also add the access token as ``requestToken`` query parameter.
        """
        kwargs.setdefault("timeout", DEFAULT_TIMEOUT)
        headers = dict(kwargs.pop("headers", {}))

        response = None
        for _ in range(2):
            token, _ = self.get_session()
            if path.startswith(("http://", "https://")):
                url = path
            else:
                url = "{}/{}".format(PPUBS_API_URL, path.lstrip("/"))
            if authorize:
                url = add_url_parameter(url, "requestToken", token)
            headers["x-access-token"] = token

            response = self.http.request(method, url, headers=headers, **kwargs)
            if response.status_code != 401:
                return response

            logger.info("USPTO PPUBS: session expired, renewing")
            with self._lock:
                self._token = None

        return response

    def get(self, path: str, **kwargs) -> requests.Response:
        """
        Issue an authenticated GET request.

        The access token is also added as ``requestToken`` query parameter, just
        like the PPUBS web application does it. Image requests authenticated
        through the ``x-access-token`` header only are throttled to one request
        per ten seconds, which renders acquiring multi-page documents
        impracticable.
        """
        return self.request("get", path, authorize=True, **kwargs)

    def post(self, path: str, **kwargs) -> requests.Response:
        """Issue an authenticated POST request."""
        return self.request("post", path, **kwargs)

    def get_pdf_url(self, document_number: str, token: t.Optional[str] = None) -> t.Optional[str]:
        """Build the direct PDF URL for the first candidate of a document number."""
        candidates = document_candidates(document_number)
        if not candidates:
            return None
        token = token or self.get_token()
        source, document_id = candidates[0]
        return build_pdf_url(document_id, source, token)

    def fetch_pdf(self, document_number: str) -> t.Optional[bytes]:
        """
        Download a full PDF from PPUBS, or return ``None`` when it is not available.

        Raises ``PpubsSessionError`` when no session token can be obtained and
        ``PpubsRateLimitError`` when PPUBS keeps answering with HTTP 429.
        """
        candidates = document_candidates(document_number)
        if not candidates:
            return None

        with self._lock:
            token = self.get_token()

            for source, document_id in candidates:
                content = self._fetch_candidate(source, document_id, token)
                if content is not None:
                    logger.info("USPTO PPUBS: downloaded PDF for %s from %s", document_id, source)
                    return content

        logger.warning("USPTO PPUBS: no direct PDF available for %s", document_number)
        return None

    def _fetch_candidate(self, source: str, document_id: str, token: str) -> t.Optional[bytes]:
        """Download one document candidate, refreshing tokens and backing off on 429."""
        url = build_pdf_url(document_id, source, token)

        for attempt in range(3):
            response = self._request_pdf(url)

            if response.status_code == 200:
                content = response.content
                if content.startswith(b"%PDF"):
                    return content
                logger.warning("USPTO PPUBS: response for %s is not a PDF", document_id)
                return None

            if response.status_code == 401:
                if attempt == 0:
                    logger.info("USPTO PPUBS: refreshing expired session token")
                    token = self.get_token(refresh=True)
                    url = build_pdf_url(document_id, source, token)
                    continue
                logger.warning("USPTO PPUBS: unauthorized for %s even after token refresh", document_id)
                return None

            if response.status_code == 429:
                backoff = self._retry_after(response)
                logger.warning("USPTO PPUBS: rate limited, retrying %s in %.1fs", document_id, backoff)
                self.sleep(backoff)
                continue

            if response.status_code == 404:
                logger.debug("USPTO PPUBS: document %s not found in %s", document_id, source)
                return None

            logger.warning(
                "USPTO PPUBS: downloading %s failed. status=%s", document_id, response.status_code)
            return None

        raise PpubsRateLimitError(
            "USPTO PPUBS rate limit exceeded while downloading {}".format(document_id))

    def _request_pdf(self, url: str) -> requests.Response:
        """Request a PDF URL after applying the outbound request interval."""
        self._throttle()
        return self.http.get(
            url,
            timeout=DEFAULT_TIMEOUT,
            headers={"Accept": "application/pdf, */*"},
        )

    def _throttle(self):
        """Wait until the minimum interval since the previous request has elapsed."""
        if self._last_request is not None:
            delay = self.request_interval - (self.clock() - self._last_request)
            if delay > 0:
                self.sleep(delay)
        self._last_request = self.clock()

    @staticmethod
    def _retry_after(response: requests.Response) -> float:
        """Return the server's retry delay, or a conservative default."""
        value = response.headers.get("Retry-After")
        if value is None:
            return DEFAULT_RATE_LIMIT_BACKOFF
        try:
            return max(float(value), 1.0)
        except (TypeError, ValueError):
            return DEFAULT_RATE_LIMIT_BACKOFF
