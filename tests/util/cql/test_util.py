# -*- coding: utf-8 -*-
import pytest

from patzilla.util.cql import util
from patzilla.util.cql.util import has_booleans, pair_to_cql, should_be_quoted


def test_unknown_field_is_ignored():
    assert pair_to_cql("ops", "does-not-exist", "value") is None
    assert pair_to_cql("ops", "priodate", "2020") is None


def test_ops_simple_fields():
    assert pair_to_cql("ops", "patentnumber", "EP666666") == {"query": "pn=(EP666666)"}
    assert pair_to_cql("ops", "fulltext", "wind") == {"query": "txt=(wind)"}


def test_ops_applicant_and_inventor_quoting():
    assert pair_to_cql("ops", "applicant", "ACME Corp") == {"query": 'pa=("ACME Corp")'}
    assert pair_to_cql("ops", "inventor", '"ACME Corp"') == {"query": 'in=("ACME Corp")'}
    assert pair_to_cql("ops", "applicant", "ACME or Example") == {"query": "pa=(ACME or Example)"}


def test_ops_pubdate_range():
    assert pair_to_cql("ops", "pubdate", "within 2014-01-01,2014-01-31") == {
        "query": 'pd within "2014-01-01,2014-01-31"'
    }
    assert pair_to_cql("ops", "pubdate", "within 2014-01-01,") == {
        "error": True,
        "message": 'OPS only accepts full date ranges in "within" expressions',
    }
    assert pair_to_cql("ops", "pubdate", "2014-2015") == {
        "query": 'pd within "2014,2015"'
    }


def test_depatisnet_year_and_ranges():
    assert pair_to_cql("depatisnet", "pubdate", "2014") == {"query": "py=(2014)"}
    assert pair_to_cql("depatisnet", "pubdate", "1990-2014") == {
        "query": "py >= 1990 and py <= 2014"
    }
    assert pair_to_cql("depatisnet", "pubdate", "within 2014-01-01,2014-01-31") == {
        "query": "pub >= 01.01.2014 and pub <= 31.01.2014"
    }
    assert pair_to_cql("depatisnet", "pubdate", "2014-01-01") == {
        "query": "pub=(01.01.2014)"
    }


def test_depatisnet_date_conversion_error(monkeypatch):
    def broken_iso_to_german(value):
        raise ValueError("invalid date")

    monkeypatch.setattr(util, "iso_to_german", broken_iso_to_german)
    with pytest.raises(AttributeError):
        # The legacy code accesses ``ex.message``, which does not exist on Python 3.
        pair_to_cql("depatisnet", "pubdate", "2014-01-01")


def test_depatisnet_special_fields():
    assert pair_to_cql("depatisnet", "patentnumber", "DE") == {"query": "pcod=(DE)"}
    assert pair_to_cql("depatisnet", "applicant", ' "ACME Corp" ') == {
        "query": "pa=(ACME(L)Corp)"
    }
    assert pair_to_cql("depatisnet", "inventor", "Jane Doe") == {
        "query": "in=(Jane(L)Doe)"
    }
    assert pair_to_cql("depatisnet", "fulltext", "auto*") == {"query": "bi=(auto?)"}
    assert pair_to_cql("depatisnet", "fulltext", "auto?") == {"query": "bi=(auto!)"}


def test_boolean_and_quoting_helpers():
    assert has_booleans("wind OR solar") is True
    assert has_booleans("wind AND solar") is True
    assert has_booleans("wind NOT solar") is True
    assert has_booleans("wind solar") is False

    assert should_be_quoted("ACME Corp") is True
    assert should_be_quoted('"ACME Corp"') is False
    assert should_be_quoted("ACME or Example") is False
    assert should_be_quoted("ACME=Example") is False
    assert should_be_quoted("ACME") is False
