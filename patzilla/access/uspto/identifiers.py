# -*- coding: utf-8 -*-
# (c) 2026 Andreas Motl <andreas.motl@ip-tools.org>
"""Normalize USPTO application identifiers for the Open Data Portal."""
import re

__all__ = [
    "looks_like_application_number",
    "sanitize_application_number",
]

_SERIES_APPLICATION_PATTERN = re.compile(r"^(\d{2})\s*/\s*(\d{6})$")
_PCT_APPLICATION_PATTERN = re.compile(
    r"^PCT\s*/?\s*([A-Z]{2})\s*(\d{2}|\d{4})\s*/?\s*(\d{5,6})$"
)


def _compact(value):
    """Remove separators that may appear inside an application number."""
    return re.sub(r"[\s,]", "", value or "").upper()


def looks_like_application_number(value):
    """Return True for a series-code or PCT application number."""
    compact = _compact(value)
    return bool(
        _SERIES_APPLICATION_PATTERN.match(compact)
        or _PCT_APPLICATION_PATTERN.match(compact)
    )


def sanitize_application_number(value):
    """
    Return the ODP form of a series-code or PCT application number.

    A bare eight-digit number is intentionally not handled here because it is
    ambiguous with a granted patent number. Returns ``None`` for other values.
    """
    compact = _compact(value)
    match = _SERIES_APPLICATION_PATTERN.match(compact)
    if match:
        return "".join(match.groups())

    match = _PCT_APPLICATION_PATTERN.match(compact)
    if match:
        country, year, serial = match.groups()
        if len(year) == 2:
            year = ("19" if int(year) >= 78 else "20") + year
        return "PCT{}{}{}".format(country, year, serial.zfill(6))

    return None
