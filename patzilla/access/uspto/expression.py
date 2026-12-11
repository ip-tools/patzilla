# -*- coding: utf-8 -*-
# (c) 2026 Andreas Motl <andreas.motl@ip-tools.org>
"""
Translate PatZilla comfort form criteria to USPTO ODP Lucene queries.

The ODP Patent Data API accepts Lucene query syntax over fields of the patent
file wrapper. This module implements the small mapping needed by the PatZilla
query builder.

- https://data.uspto.gov/apis/patent-file-wrapper/search
- https://lucenetutorial.com/lucene-query-syntax.html
"""
import re
import logging
import typing as t

from patzilla.access.uspto.identifiers import (
    looks_like_application_number,
    sanitize_application_number,
)
from patzilla.util.date import parse_date_universal, parse_date_within, year_range_to_within
from patzilla.util.numbers.common import split_patent_number
from patzilla.util.numbers.normalize import normalize_patent

logger = logging.getLogger(__name__)

# CPC symbols are stored in a fixed-width form such as ``H01L  21/02``.
_CPC_SYMBOL_PATTERN = re.compile(
    r"^([A-HY]\d{2}[A-Z])\s*(\d{1,4})\s*/\s*(\d{1,6})$"
)
_CPC_GROUP_PATTERN = re.compile(r"^([A-HY]\d{2}[A-Z])\s*(\d{1,4})\*?$")
_CPC_SUBCLASS_PATTERN = re.compile(r"^[A-HY]\d{2}[A-Z]$")
_CPC_WILDCARD_PATTERN = re.compile(r"^[A-Z0-9*?]+$")

# Single US patent or publication numbers may contain separators that are
# confused with the commas separating several numbers.
_US_PATENT_PATTERN = re.compile(r"^(?:US)?(?:D|RE|PP|H|T)?\d{1,8}(?:[A-Z]\d?)?$")
_US_PUBLICATION_PATTERN = re.compile(r"^(?:US)?\d{11}(?:[A-Z]\d?)?$")


class USPTOSearchParser:
    """Extract keywords from an ODP Lucene query for highlighting."""

    keywords_origin = "lucene"

    # Fields whose values are useful for highlighting search results.
    keyword_fields = (
        "inventionTitle",
        "inventorNameText",
        "firstApplicantName",
        "cpcClassificationBag",
        "patentNumber",
        "earliestPublicationNumber",
    )

    def __init__(self, expression: str):
        """Store the query expression for keyword extraction."""
        self.expression = expression or ""

    @property
    def keywords(self):
        """Extract unique term values from supported query fields."""
        keywords = []
        for field in self.keyword_fields:
            pattern = r"{}\s*:\s*(\([^)]*\)|\"[^\"]*\"|\S+)".format(re.escape(field))
            for match in re.finditer(pattern, self.expression):
                value = match.group(1).strip()
                value = value.strip("()").strip('"')
                if value and value not in ("*", "*:*"):
                    keywords.append(value)
        return list(dict.fromkeys(keywords))


class USPTOExpression:
    """Translate discrete comfort form field values to ODP Lucene query syntax."""

    # Map canonical PatZilla field names to ODP Lucene fields.
    datasource_indexnames = {
        "patentnumber": "applicationMetaData.patentNumber",
        "applicant": "applicationMetaData.firstApplicantName",
        "inventor": "applicationMetaData.inventorBag.inventorNameText",
        "class": "applicationMetaData.cpcClassificationBag",
        "appdate": "applicationMetaData.filingDate",
        "pubdate": "applicationMetaData.earliestPublicationDate",
        "grantdate": "applicationMetaData.grantDate",
    }

    @classmethod
    def pair_to_lucene(cls, key, value, modifiers=None):
        """Translate one comfort form field into an ODP query fragment."""
        try:
            if key == "patentnumber":
                return {"query": cls._patent_number(value)}
            if key == "fulltext":
                return {"query": cls._fulltext(value)}
            if key == "country":
                return cls._country(value)
            if key in ("appdate", "pubdate", "grantdate"):
                return {"query": cls._date_range(key, value)}
            if key == "class":
                return {"query": cls._classification(value)}
            if key in ("applicant", "inventor"):
                fieldname = cls.datasource_indexnames[key]
                return {"query": cls._field_expression(fieldname, value)}
        except ValueError as ex:
            return {"error": True, "message": str(ex)}

        logger.warning("USPTO ODP query: Unknown field '%s'", key)
        return {"error": True, "message": "Field '{}' is not supported by USPTO ODP.".format(key)}

    @classmethod
    def _patent_number(cls, value):
        """Search all USPTO document number fields for one or more numbers."""
        expressions = []
        for term in cls._number_terms(value):
            application_number = sanitize_application_number(term)
            if application_number:
                expressions.append("applicationNumberText:{}".format(application_number))
                continue

            # Remove separators. A ``US`` prefix may be missing, so restore it
            # before normalization. This reads patents, publications, and
            # numbers with kind codes such as ``US 10,000,000 B2``.
            candidate = re.sub(r"[\s,/\-]", "", term).upper()
            if not candidate:
                continue
            if candidate[0].isdigit() or re.match(r"^(?:D|RE|PP|H|T)\d", candidate):
                candidate = "US" + candidate
            normalized = normalize_patent(candidate, for_ops=False)
            if not normalized:
                raise ValueError("Invalid patent number: {}".format(term))
            document = split_patent_number(normalized)
            if not document or document.get("country") != "US":
                raise ValueError("USPTO ODP only supports US patent numbers: {}".format(term))
            number = document["number"]

            if len(number) == 11 and number.startswith("20") and number.isdigit():
                # ODP stores publication numbers with a US prefix and kind code.
                parts = [f"applicationMetaData.earliestPublicationNumber:*{number}*"]
            else:
                if "number-type" in document:
                    # Subtype patent numbers are stored without zero padding.
                    patent_number = document["number-type"] + (
                        document.get("number-real") or ""
                    ).lstrip("0")
                else:
                    patent_number = number.lstrip("0") or number
                parts = [f"applicationMetaData.patentNumber:{patent_number}"]
                if len(number) == 8 and number.isdigit():
                    parts.append(f"applicationNumberText:{number}")

            expressions.extend(parts)

        if not expressions:
            raise ValueError("Invalid patent number expression: {}".format(value))
        return "({})".format(" OR ".join(expressions))

    @staticmethod
    def _number_terms(value):
        """Split a number list without breaking thousands separators."""
        value = value.strip()
        if not value:
            return []
        if _is_single_number(value):
            return [value]

        terms = re.split(r"\s+or\s+", value, flags=re.IGNORECASE)
        if len(terms) == 1:
            if re.search(r",\s+", value):
                # A comma followed by whitespace separates list items, while
                # one inside a number is a thousands separator.
                terms = re.split(r",\s+", value)
            else:
                terms = value.split(",")
        return [term.strip(" ,") for term in terms if term.strip(" ,")]

    @classmethod
    def _classification(cls, value):
        """Normalize CPC symbols to the fixed-width form ODP stores."""
        terms = [
            term.strip()
            for term in re.split(r"\s+or\s+|,", value, flags=re.IGNORECASE)
            if term.strip()
        ]
        if not terms:
            raise ValueError("Empty query value")

        expressions = []
        for term in terms:
            normalized = term.upper()

            match = _CPC_SYMBOL_PATTERN.match(normalized)
            if match:
                subclass, main_group, subgroup = match.groups()
                expressions.append(
                    '"{}{:>4}/{}"'.format(subclass, int(main_group), subgroup)
                )
                continue

            # A main-group prefix is sent unquoted, so its padding spaces and
            # the slash are backslash-escaped.
            match = _CPC_GROUP_PATTERN.match(normalized)
            if match:
                subclass, main_group = match.groups()
                main_group = str(int(main_group))
                padding = "\\ " * (4 - len(main_group))
                expressions.append(f"{subclass}{padding}{main_group}\\/*")
                continue

            if _CPC_SUBCLASS_PATTERN.match(normalized):
                expressions.append(f"{normalized}*")
                continue

            if _CPC_WILDCARD_PATTERN.match(normalized) and (
                "*" in normalized or "?" in normalized
            ):
                expressions.append(normalized)
                continue

            raise ValueError("Invalid CPC classification: {}".format(term))

        fieldname = cls.datasource_indexnames["class"]
        return "{}:({})".format(fieldname, " OR ".join(expressions))

    @classmethod
    def _fulltext(cls, value):
        """Search the text-like ODP fields available for an application."""
        value = cls._quote(value)
        fields = [
            "applicationMetaData.inventionTitle",
            "applicationMetaData.firstApplicantName",
            "applicationMetaData.inventorBag.inventorNameText",
        ]
        parts = ["{}:({})".format(field, value) for field in fields]
        return "({})".format(" OR ".join(parts))

    @classmethod
    def _country(cls, value):
        """Translate a country criterion; ODP only contains US documents."""
        entries = [entry.strip().upper() for entry in re.split(r"\s+or\s+|,", value, flags=re.IGNORECASE)]
        entries = [entry for entry in entries if entry]
        if entries and all(entry == "US" for entry in entries):
            # The ODP only contains US applications, so no constraint is needed.
            return {"query": "applicationNumberText:*"}
        if entries:
            raise ValueError("USPTO ODP only contains US documents, unable to filter by: {}".format(value))
        return {"query": "applicationNumberText:*"}

    @classmethod
    def _date_range(cls, key, value):
        """Translate a date or date-range criterion for an ODP date field."""
        fieldname = cls.datasource_indexnames[key]
        value = value.strip()

        # A single year, e.g. "2020".
        if len(value) == 4 and value.isdigit():
            return "{}:[{}-01-01 TO {}-12-31]".format(fieldname, value, value)

        # Ranges like "1990-2014", or "within 1990,2014".
        value = year_range_to_within(value)
        if "within" in value:
            within_dates = parse_date_within(value)
            startdate = within_dates["startdate"]
            enddate = within_dates["enddate"]
            if startdate and len(startdate) == 4 and startdate.isdigit():
                startdate = startdate + "-01-01"
            if enddate and len(enddate) == 4 and enddate.isdigit():
                enddate = enddate + "-12-31"
            startdate = cls._format_date(startdate) if startdate else "*"
            enddate = cls._format_date(enddate) if enddate else "*"
            return "{}:[{} TO {}]".format(fieldname, startdate, enddate)

        # A single date.
        return "{}:{}".format(fieldname, cls._format_date(value))

    @staticmethod
    def _format_date(value):
        """Format a date value for ODP's ISO date syntax."""
        parsed = parse_date_universal(value)
        if not parsed:
            raise ValueError("Invalid date expression: {}".format(value))
        return parsed.format("YYYY-MM-DD")

    @classmethod
    def _field_expression(cls, fieldname, value):
        """Build a field-scoped expression, quoting values when necessary."""
        value = value.strip()
        if not value:
            raise ValueError("Empty query value")
        parts = _QUOTED_SEGMENT_PATTERN.split(value)
        has_booleans = False
        for index in range(0, len(parts), 2):
            parts[index], count = _BOOLEAN_OPERATOR_PATTERN.subn(lambda match: match[0].upper(), parts[index])
            has_booleans |= bool(count)
        value = "".join(parts) if has_booleans else cls._quote(value)
        return "{}:({})".format(fieldname, value)

    @staticmethod
    def _quote(value):
        """Quote a value when it contains whitespace."""
        value = value.strip()
        if value and not value.startswith('"') and " " in value:
            return '"{}"'.format(value)
        return value


def _is_single_number(value):
    """Return True when a value is one number with formatting separators."""
    if looks_like_application_number(value):
        return True
    compact = re.sub(r"[\s,/\-]", "", value).upper()
    return bool(
        _US_PATENT_PATTERN.match(compact)
        or _US_PUBLICATION_PATTERN.match(compact)
    )


# Short field aliases used by the query builder. ODP requires fully qualified
# field paths, so they are expanded before submitting a query.
USPTO_FIELD_ALIASES = {
    "patentNumber": "applicationMetaData.patentNumber",
    "earliestPublicationNumber": "applicationMetaData.earliestPublicationNumber",
    "inventionTitle": "applicationMetaData.inventionTitle",
    "firstApplicantName": "applicationMetaData.firstApplicantName",
    "inventorBag.inventorNameText": "applicationMetaData.inventorBag.inventorNameText",
    "inventorNameText": "applicationMetaData.inventorBag.inventorNameText",
    "cpcClassificationBag": "applicationMetaData.cpcClassificationBag",
    "uspcSymbolText": "applicationMetaData.uspcSymbolText",
    "filingDate": "applicationMetaData.filingDate",
    "grantDate": "applicationMetaData.grantDate",
    "earliestPublicationDate": "applicationMetaData.earliestPublicationDate",
    "applicationStatusDate": "applicationMetaData.applicationStatusDate",
    "applicationTypeLabelName": "applicationMetaData.applicationTypeLabelName",
    "applicationTypeCode": "applicationMetaData.applicationTypeCode",
    "applicationTypeCategory": "applicationMetaData.applicationTypeCategory",
    "applicationStatusDescriptionText": "applicationMetaData.applicationStatusDescriptionText",
    "applicationStatusCode": "applicationMetaData.applicationStatusCode",
    "examinerNameText": "applicationMetaData.examinerNameText",
    "groupArtUnitNumber": "applicationMetaData.groupArtUnitNumber",
    "assigneeBag.assigneeNameText": "applicationMetaData.assignmentBag.assigneeBag.assigneeNameText",
}

_USPTO_FIELD_ALIAS_PATTERN = re.compile(
    r'(?<![\w."\'])({})(?=\s*:)'.format(
        "|".join(re.escape(name) for name in sorted(USPTO_FIELD_ALIASES, key=len, reverse=True))
    )
)

_BOOLEAN_OPERATOR_PATTERN = re.compile(r"(?<![^\s(\[{])(or|and|not|to)(?![^\s)\]}])", re.IGNORECASE)
_QUOTED_SEGMENT_PATTERN = re.compile(r'("(?:\\.|[^"\\])*")')


def expand_field_aliases(expression: t.Optional[str]) -> t.Optional[str]:
    """
    Expand short query builder field aliases to fully qualified ODP field paths.

    Existing qualified paths and quoted values are left untouched.
    """
    if not expression:
        return expression

    # Only expand field qualifiers outside of quoted values.
    parts = _QUOTED_SEGMENT_PATTERN.split(expression)
    for index, part in enumerate(parts):
        if index % 2 == 0:
            parts[index] = _USPTO_FIELD_ALIAS_PATTERN.sub(
                lambda match: USPTO_FIELD_ALIASES[match.group(1)],
                part,
            )
    return "".join(parts)
