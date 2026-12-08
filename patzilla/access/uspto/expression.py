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

from patzilla.util.date import parse_date_universal, parse_date_within, year_range_to_within
from patzilla.util.numbers.common import split_patent_number
from patzilla.util.numbers.normalize import normalize_patent

logger = logging.getLogger(__name__)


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
    datasource_indexnames = {        "patentnumber": "applicationMetaData.patentNumber",
        "applicant": "applicationMetaData.firstApplicantName",
        "inventor": "applicationMetaData.inventorBag.inventorNameText",
        "class": "applicationMetaData.cpcClassificationBag",
        "appdate": "applicationMetaData.filingDate",
        "pubdate": "applicationMetaData.earliestPublicationDate",
        "grantdate": "applicationMetaData.grantDate",
    }

    fieldnames = [
        "applicationMetaData.patentNumber",
        "applicationMetaData.earliestPublicationNumber",
        "applicationMetaData.applicationNumberText",
        "applicationMetaData.inventionTitle",
        "applicationMetaData.firstApplicantName",
        "applicationMetaData.inventorBag.inventorNameText",
        "applicationMetaData.cpcClassificationBag",
        "applicationMetaData.filingDate",
        "applicationMetaData.grantDate",
        "applicationMetaData.earliestPublicationDate",
        "applicationMetaData.applicationStatusDate",
    ]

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
            if key in ("applicant", "inventor", "class"):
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
        for term in re.split(r"\s+or\s+|,", value, flags=re.IGNORECASE):
            term = term.strip()
            if not term:
                continue
            if term.isdigit():
                term = "US" + term
            normalized = normalize_patent(term, for_ops=False)
            if not normalized:
                raise ValueError("Invalid patent number: {}".format(term))
            document = split_patent_number(normalized)
            number = document["number"]

            if len(number) >= 11 and number.startswith("20"):
                fields = ["applicationMetaData.earliestPublicationNumber"]
            elif len(number) == 8:
                fields = [
                    "applicationMetaData.patentNumber",
                    "applicationMetaData.earliestPublicationNumber",
                    "applicationMetaData.applicationNumberText",
                ]
            else:
                fields = [
                    "applicationMetaData.patentNumber",
                    "applicationMetaData.earliestPublicationNumber",
                ]

            parts = ["{}:{}".format(field, number) for field in fields]
            expressions.append("({})".format(" OR ".join(parts)))

        if not expressions:
            raise ValueError("Invalid patent number expression: {}".format(value))
        return " OR ".join(expressions)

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
            return {"query": "applicationMetaData.applicationNumberText:*"}
        if entries:
            raise ValueError("USPTO ODP only contains US documents, unable to filter by: {}".format(value))
        return {"query": "applicationMetaData.applicationNumberText:*"}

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
        if cls._has_booleans(value) or value.startswith('"'):
            return "{}:({})".format(fieldname, value)
        return "{}:({})".format(fieldname, cls._quote(value))

    @staticmethod
    def _quote(value):
        """Quote a value when it contains whitespace."""
        value = value.strip()
        if value and not value.startswith('"') and " " in value:
            return '"{}"'.format(value)
        return value

    @staticmethod
    def _has_booleans(value):
        """Return whether a value contains boolean or range operators."""
        return bool(re.search(r"\b(or|and|not|to)\b", value, flags=re.IGNORECASE))


# Short field aliases used by the query builder. ODP requires fully qualified
# field paths, so they are expanded before submitting a query.
USPTO_FIELD_ALIASES = {
    "patentNumber": "applicationMetaData.patentNumber",
    "earliestPublicationNumber": "applicationMetaData.earliestPublicationNumber",
    "applicationNumberText": "applicationMetaData.applicationNumberText",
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
