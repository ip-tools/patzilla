# -*- coding: utf-8 -*-
import json
from types import SimpleNamespace

from patzilla.util.expression.keywords import (
    clean_keyword,
    compute_keywords,
    keywords_from_boolean_expression,
    keywords_to_response,
    scan_keywords,
)


def test_clean_keyword():
    assert clean_keyword('  "wind*"  ') == "wind"
    assert clean_keyword('(solar?)') == "solar"


def test_keywords_from_boolean_expression():
    assert keywords_from_boolean_expression("txt", 'wind or solar AND "water power" not coal') == [
        "wind",
        "solar",
        "water power",
        "coal",
    ]
    assert keywords_from_boolean_expression("country", "DE or FR") == []


def test_scan_keywords_walks_operand_tree():
    tree = SimpleNamespace(
        leftOperand=SimpleNamespace(index="ti", term='"wind power"'),
        rightOperand=SimpleNamespace(
            leftOperand=SimpleNamespace(index="pa", term="ACME"),
            rightOperand=SimpleNamespace(index="unknown", term="ignored"),
        ),
    )

    keywords = []
    scan_keywords(tree, keywords)
    assert keywords == ["wind power", "ACME"]

    # Missing operands and empty operations are ignored.
    scan_keywords(None, keywords)
    scan_keywords(SimpleNamespace(index="zz", term="ignored"), keywords)

    assert set(compute_keywords(tree)) == {"wind power", "ACME"}


def test_keywords_to_response():
    search = SimpleNamespace(keywords_origin="ops", keywords=["wind", "solar"])
    response = SimpleNamespace(headers={})

    keywords_to_response(response, search)

    assert json.loads(response.headers["X-PatZilla-Query-Keywords"]) == ["wind", "solar"]
