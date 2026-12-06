# -*- coding: utf-8 -*-
import json
from types import SimpleNamespace
from typing import Any, cast
from unittest.mock import Mock

import arrow
import pytest
from fastapi import Response

from patzilla.navigator.services import analytics


def test_prettyjson():
    response = analytics.prettyjson({"b": 2, "a": 1})
    assert response.media_type == "application/json"
    assert json.loads(response.body) == {"a": 1, "b": 2}


def test_decode_expression_from_query():
    assert analytics._decode_expression_from_query({"datasource": "OPS", "pn": "EP1"}) == {
        "datasource": "ops",
        "criteria": {"pn": "EP1"},
    }
    assert analytics._decode_expression_from_query({"pn": "EP1"}) == {
        "criteria": {"pn": "EP1"},
    }


def test_analytics_family_handler(monkeypatch):
    monkeypatch.setattr(
        analytics,
        "_decode_expression_from_query",
        lambda params: {"datasource": "ops", "criteria": {"pn": "EP1"}},
    )
    monkeypatch.setattr(
        analytics,
        "make_expression_filter",
        lambda data: {"expression": "pn=EP1"},
    )
    monkeypatch.setattr(analytics, "analytics_family", lambda client, query: {"query": query})

    response = analytics.analytics_family_handler("client", {"q": "x"})
    assert json.loads(response.body) == {"query": "pn=EP1"}


def test_analytics_daterange_handler(monkeypatch):
    monkeypatch.setattr(
        analytics,
        "_decode_expression_from_query",
        lambda params: {"datasource": "ops", "criteria": {"pn": "EP1"}},
    )
    monkeypatch.setattr(analytics, "get_ops_client", lambda state, user, vendor: "ops-client")
    monkeypatch.setattr(analytics, "analytics_daterange", lambda *args, **kwargs: [{"x": 1}])

    response = analytics.analytics_daterange_handler(
        "OLDEST",
        params={},
        state=cast(Any, "state"),
        user=cast(Any, "user"),
        vendor=cast(Any, "vendor"),
    )
    assert json.loads(response.body) == [{"x": 1}]

    monkeypatch.setattr(
        analytics,
        "_decode_expression_from_query",
        lambda params: {"datasource": "sip", "criteria": {"pn": "EP1"}},
    )
    monkeypatch.setattr(analytics, "client_dependency", lambda *args: lambda *a: "sip-client")
    response = analytics.analytics_daterange_handler(
        "newest",
        params={},
        state=cast(Any, "state"),
        user=cast(Any, "user"),
        vendor=cast(Any, "vendor"),
    )
    assert json.loads(response.body) == [{"x": 1}]


def test_query_date_range_narrower_init():
    oldest = analytics.QueryDateRangeNarrower(
        "ops", {"pn": "EP1"}, analytics.QueryDateRangeNarrower.OLDEST
    )
    assert oldest.date_from.year == 1800
    assert oldest.date_to.year == 1899
    assert oldest.factor == 1

    newest = analytics.QueryDateRangeNarrower(
        "ops", {"pn": "EP1"}, analytics.QueryDateRangeNarrower.NEWEST
    )
    assert newest.date_from.year == 2000
    assert newest.factor == -1

    with pytest.raises(ValueError):
        analytics.QueryDateRangeNarrower("ops", {}, 99)


def test_query_date_range_narrower_predicates():
    fsm = analytics.QueryDateRangeNarrower("ops", {}, analytics.QueryDateRangeNarrower.NEWEST)
    fsm.hits = 0
    assert fsm.no_hits() is True
    assert fsm.is_ready() is False
    fsm.hits = 50
    assert fsm.is_ready() is True
    fsm.hits = 51
    assert fsm.is_ready() is False


def test_query_date_range_narrower_ranges():
    fsm = analytics.QueryDateRangeNarrower("ops", {}, analytics.QueryDateRangeNarrower.OLDEST)
    original_to = fsm.date_to
    fsm.range_whole_left()
    assert fsm.date_to < original_to

    original_from, original_to = fsm.date_from, fsm.date_to
    fsm.range_left_right()
    assert fsm.date_from > original_from
    assert fsm.date_to > original_to

    original_delta = fsm.delta
    fsm.range_shrink()
    assert fsm.delta == original_delta / 2

    fsm = analytics.QueryDateRangeNarrower("ops", {}, analytics.QueryDateRangeNarrower.NEWEST)
    original_from, original_to = fsm.date_from, fsm.date_to
    original_delta = fsm.delta
    fsm.range_whole_right()
    assert fsm.date_from > original_from
    fsm.range_right_left()
    assert fsm.date_from == original_from
    assert fsm.date_to == original_to - original_delta

    fsm.range_next_century()
    assert fsm.date_from.year == 1900


def test_query_date_range_narrower_bounds():
    fsm = analytics.QueryDateRangeNarrower("ops", {}, analytics.QueryDateRangeNarrower.OLDEST)
    fsm.date_from = arrow.get("2200-01-01")
    assert fsm.is_century_out_of_bounds() is True
    fsm.date_from = arrow.get("2000-01-01")
    fsm.date_to = arrow.get("1799-12-31")
    assert fsm.is_century_out_of_bounds() is True
    fsm.date_to = arrow.get("1900-01-01")
    assert fsm.is_century_out_of_bounds() is False


def test_query_date_range_narrower_runquery(monkeypatch):
    monkeypatch.setattr(
        analytics,
        "make_expression_filter",
        lambda data: {"expression": data["criteria"]["pubdate"]},
    )
    monkeypatch.setattr(analytics, "query_ops", lambda client, query, limit: ({"ops": True}, 1))
    monkeypatch.setattr(analytics, "query_depatisnet", lambda query, limit: ({"depatisnet": True}, 2))
    monkeypatch.setattr(analytics, "query_sip", lambda client, query, limit: ({"sip": True}, 3))

    fsm = analytics.QueryDateRangeNarrower("ops", {"pn": "EP1"}, analytics.QueryDateRangeNarrower.NEWEST)
    fsm.runquery()
    assert fsm.response == {"ops": True}
    assert fsm.hits == 1
    assert fsm.querycount == 1

    fsm = analytics.QueryDateRangeNarrower("depatisnet", {"pn": "EP1"}, analytics.QueryDateRangeNarrower.NEWEST)
    fsm.runquery()
    assert fsm.hits == 2

    fsm = analytics.QueryDateRangeNarrower("sip", {"pn": "EP1"}, analytics.QueryDateRangeNarrower.NEWEST)
    fsm.runquery()
    assert fsm.hits == 3

    fsm = analytics.QueryDateRangeNarrower("unknown", {}, analytics.QueryDateRangeNarrower.NEWEST)
    with pytest.raises(ValueError):
        fsm.runquery()


def test_analytics_daterange(monkeypatch):
    class FakeFSM:
        def __init__(self, datasource, kind):
            self.datasource = datasource
            self.kind = kind
            self.response = None

    def factory(datasource, criteria, kind, client=None):
        fsm = FakeFSM(datasource, kind)
        if datasource == "ops":
            fsm.response = {"ops": True}
        elif datasource == "depatisnet":
            fsm.response = {"results": [{"pubdate": "2020-02-01"}, {"pubdate": "2020-01-01"}]}
        elif datasource == "sip":
            fsm.response = {"details": [{"Priority": "2020-02-01"}, {"Priority": "2020-01-01"}]}
        return fsm

    monkeypatch.setattr(analytics, "QueryDateRangeNarrower", factory)
    setattr(factory, "OLDEST", 1)
    setattr(factory, "NEWEST", 2)
    monkeypatch.setattr(
        analytics,
        "_result_list_compact",
        lambda response: [{"pubdate": "2020-02-01"}, {"pubdate": "2020-01-01"}],
    )

    items = analytics.analytics_daterange("ops", "newest", {})
    assert [item["pubdate"] for item in items] == ["2020-02-01", "2020-01-01"]

    items = analytics.analytics_daterange("depatisnet", "oldest", {})
    assert [item["pubdate"] for item in items] == ["2020-01-01", "2020-02-01"]

    items = analytics.analytics_daterange("sip", "newest", {})
    assert [item["Priority"] for item in items] == ["2020-02-01", "2020-01-01"]

    with pytest.raises(ValueError):
        analytics.analytics_daterange("unknown", "newest", {})


def test_query_helpers(monkeypatch):
    payload = {"ops:world-patent-data": {"ops:biblio-search": {"@total-result-count": "7"}}}
    monkeypatch.setattr(analytics, "ops_published_data_search", lambda *args: payload)
    response, total = analytics.query_ops("client", "query", limit=5)
    assert response is payload
    assert total == 7

    monkeypatch.setattr(analytics, "dpma_published_data_search", lambda query, limit: {"hits": 3, "results": []})
    response, total = analytics.query_depatisnet("query", limit=5)
    assert total == 3

    monkeypatch.setattr(
        analytics,
        "sip_published_data_search",
        lambda client, query, options: {"meta": {"MemCount": "4"}},
    )
    response, total = analytics.query_sip("client", "query", limit=5)
    assert total == 4


def test_analytics_applicants_distinct_handler(monkeypatch):
    monkeypatch.setattr(
        analytics,
        "_decode_expression_from_query",
        lambda params: {"criteria": {"pn": "EP1"}},
    )
    monkeypatch.setattr(analytics, "make_expression_filter", lambda data: {"query": "q"})
    monkeypatch.setattr(
        analytics,
        "sip_published_data_crawl",
        lambda sip, kind, query, limit: {
            "details": [
                {"applicant": "ACME &amp; Co"},
                {"applicant": "ACME &amp; Co"},
                {"applicant": "Example"},
                {"applicant": None},
            ]
        },
    )

    response = analytics.analytics_applicants_distinct_handler("sip", {})
    assert json.loads(response.body) == {"ACME & Co": 2, "Example": 1, "null": 1}
