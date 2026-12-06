# -*- coding: utf-8 -*-
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
import requests
from munch import Munch

from patzilla.access.depatech import client as depatech_client
from patzilla.access.depatech.client import (
    DepaTechClient,
    DepaTechSearchResponse,
    LoginException,
    depatech_crawl,
    depatech_search,
    DepaTechException,
)
from patzilla.access.generic.exceptions import NoResultsException, SearchException
from patzilla.util.data.container import SmartMunch


class FakeResponse:
    def __init__(self, status_code=200, json_data=None, text="", content_type="application/json", reason="OK"):
        self.status_code = status_code
        self._json = json_data
        self.text = text
        self.headers = {"Content-Type": content_type}
        self.reason = reason

    def json(self):
        if self._json is None:
            raise ValueError("no json")
        return self._json


def search_payload(total=1):
    return {
        "took": 7,
        "hits": {
            "total": total,
            "hits": [
                {
                    "_id": "DE.202013003344.U1",
                    "_source": {"GT": "Rettungsensemble"},
                }
            ],
        },
    }


def make_client():
    return DepaTechClient("https://depatech.example", username="user", password="secret")


def test_search_method_rejects_strings():
    client = make_client()
    with pytest.raises(TypeError):
        client.search_method("query", None)


def test_search_method_delegates(monkeypatch):
    client = make_client()
    monkeypatch.setattr(depatech_client, "depatech_search", lambda c, q, o: "result")
    assert client.search_method(Munch(expression="q"), {}) == "result"


def test_search_real_success(monkeypatch):
    response = FakeResponse(json_data=search_payload())
    get = Mock(return_value=response)
    monkeypatch.setattr(depatech_client.requests, "get", get)

    client = make_client()
    query = Munch(expression="AB:cloud", filter="")
    result = client.search_real(query)

    assert result["numbers"] == ["DE202013003344U1"]
    assert result.meta.navigator.count_total == 1
    assert result.meta.upstream.name == "depatech"
    get.assert_called_once()
    assert get.call_args.args[0] == "https://depatech.example/es/deparom/_search"
    assert get.call_args.kwargs["params"]["q"] == "AB:cloud"
    assert get.call_args.kwargs["auth"] == ("user", "secret")


def test_search_real_deparom_uses_translator(monkeypatch):
    client = make_client()
    monkeypatch.setattr(client, "translate_deparom_query", lambda expression: "translated-query")
    post = Mock(return_value=FakeResponse(json_data=search_payload()))
    monkeypatch.setattr(depatech_client.requests, "post", post)

    query = Munch(expression="DEPAROM V1.0\n1\nAB:cloud", syntax="deparom")
    result = client.search_real(query)

    assert result.meta.navigator.count_total == 1
    post.assert_called_once()
    assert post.call_args.args[0] == "https://depatech.example/es/deparom/_search"
    assert post.call_args.kwargs["data"] == "translated-query"


def test_search_real_request_exception(monkeypatch):
    error = requests.RequestException("offline")
    setattr(error, "message", "offline")
    monkeypatch.setattr(
        depatech_client.requests,
        "get",
        Mock(side_effect=error),
    )
    client = make_client()

    with pytest.raises(SearchException):
        client.search_real(Munch(expression="q"))


def test_search_real_json_error(monkeypatch):
    payload = {
        "error": {
            "caused_by": {
                "reason": "bad query",
            }
        },
        "status": 400,
    }
    monkeypatch.setattr(
        depatech_client.requests,
        "get",
        Mock(return_value=FakeResponse(status_code=400, json_data=payload)),
    )
    client = make_client()

    with pytest.raises(SearchException) as exc_info:
        client.search_real(Munch(expression="q"))
    assert "bad query" in str(exc_info.value)


def test_search_real_json_error_without_reason(monkeypatch):
    payload = {"error": {"caused_by": {}}, "status": 500}
    monkeypatch.setattr(
        depatech_client.requests,
        "get",
        Mock(return_value=FakeResponse(status_code=500, json_data=payload)),
    )

    with pytest.raises(SearchException) as exc_info:
        make_client().search_real(Munch(expression="q"))
    assert "Reason unknown" in str(exc_info.value)


def test_search_real_unexpected_status(monkeypatch):
    monkeypatch.setattr(
        depatech_client.requests,
        "get",
        Mock(return_value=FakeResponse(status_code=302, text="redirect")),
    )

    with pytest.raises(SearchException):
        make_client().search_real(Munch(expression="q"))


def test_translate_deparom_query_success(monkeypatch):
    post = Mock(return_value=FakeResponse(json_data={"query": "translated"}))
    monkeypatch.setattr(depatech_client.requests, "post", post)

    result = make_client().translate_deparom_query("deparom:AB:cloud")
    assert JsonLoads(result) == {"query": {"query": "translated"}}
    assert "DEPAROM V1.0\n1\nAB:cloud" in post.call_args.kwargs["data"]


def test_translate_deparom_query_json_error(monkeypatch):
    payload = {"error": {"caused_by": {"reason": "bad depa query"}}, "status": 400}
    monkeypatch.setattr(
        depatech_client.requests,
        "post",
        Mock(return_value=FakeResponse(status_code=400, json_data=payload)),
    )

    with pytest.raises(SearchException) as exc_info:
        make_client().translate_deparom_query("deparom:broken")
    assert "bad depa query" in str(exc_info.value)


def test_translate_deparom_query_text_error(monkeypatch):
    monkeypatch.setattr(
        depatech_client.requests,
        "post",
        Mock(return_value=FakeResponse(status_code=500, text="plain failure", content_type="text/plain")),
    )

    with pytest.raises(SearchException) as exc_info:
        make_client().translate_deparom_query("deparom:broken")
    assert "plain failure" in str(exc_info.value)


def test_translate_deparom_query_request_exception(monkeypatch):
    error = requests.RequestException("offline")
    setattr(error, "message", "offline")
    monkeypatch.setattr(
        depatech_client.requests,
        "post",
        Mock(side_effect=error),
    )

    with pytest.raises(SearchException):
        make_client().translate_deparom_query("deparom:broken")


def test_translate_deparom_query_unexpected_status(monkeypatch):
    monkeypatch.setattr(
        depatech_client.requests,
        "post",
        Mock(return_value=FakeResponse(status_code=302, text="redirect")),
    )

    with pytest.raises(SearchException):
        make_client().translate_deparom_query("deparom:broken")


def test_search_response_document_methods():
    response = DepaTechSearchResponse(
        search_payload(),
        options=SmartMunch({"offset": 0, "limit": 250, "max_hits": 10000}),
    )
    assert response.document_to_number({"_id": "DE.202013003344.U1"}) == "DE202013003344U1"
    assert response.document_to_family_id({"fam": "123"}) == "123"


def test_depatech_search(monkeypatch):
    data = SmartMunch.munchify({"meta": {"navigator": {"count_total": 1}}})
    client = Mock()
    client.search.return_value = data
    assert depatech_search(client, Munch(expression="q"), None) is data

    client.search.return_value = SmartMunch.munchify({"meta": {"navigator": {"count_total": 0}}})
    with pytest.raises(NoResultsException):
        depatech_search(client, Munch(expression="q2"), None)


def test_depatech_search_marks_client_stale():
    client = Mock()
    client.search.side_effect = SearchException("failed")
    with pytest.raises(SearchException):
        depatech_search(client, Munch(expression="q3"), None)
    assert client.stale is True


def test_depatech_crawl(monkeypatch):
    client = Mock()
    client.crawl.return_value = "crawl-result"
    assert depatech_crawl.__wrapped__(client, "biblio", Munch(expression="q"), 10, options={}) == "crawl-result"

    client.crawl.side_effect = SyntaxError("bad query")
    with pytest.raises(SyntaxError):
        depatech_crawl.__wrapped__(client, "biblio", Munch(expression="q2"), 10, options={"x": 1})


def JsonLoads(value):
    import json

    return json.loads(value)
