# -*- coding: utf-8 -*-
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from fastapi import Response
from pymongo.errors import OperationFailure

from patzilla.access.depatech.client import LoginException
from patzilla.access.generic.exceptions import NoResultsException, SearchException, ServiceError
from patzilla.navigator.services import depatech


def test_status_handler():
    client = Mock()
    client.search_real.return_value = {"ok": True}
    assert depatech.status_upstream_depatech_handler(client) == "OK"

    client.search_real.return_value = None
    with pytest.raises(AssertionError):
        depatech.status_upstream_depatech_handler(client)


def test_search_handler_success(monkeypatch):
    params = {"expression": "pn:EP1", "filter": "", "range_begin": "260"}
    response = Response()
    client = Mock()
    search = Mock(return_value="data")

    monkeypatch.setattr(
        depatech,
        "DepaTechParser",
        lambda expression: SimpleNamespace(keywords_origin="depatech", keywords=["EP1"]),
    )
    monkeypatch.setattr(depatech, "keywords_to_response", Mock())
    monkeypatch.setattr(
        depatech,
        "request_to_options",
        lambda params, options: options.update({"limit": options["limit"]}),
    )
    monkeypatch.setattr(depatech, "depatech_search", search)

    assert depatech.depatech_published_data_search_handler(response, client, params) == "data"
    assert search.call_args.args[1].expression == "pn:EP1"
    assert search.call_args.args[2].offset == 250


@pytest.mark.parametrize(
    "exception,expected_name,expected_status",
    [
        (LoginException("login failed"), "login", 403),
        (SyntaxError("bad query"), "expression", 400),
        (SearchException("search failed"), "search", 400),
        (OperationFailure("database failed"), "internals", 400),
        (RuntimeError("unexpected"), "search", 400),
    ],
)
def test_search_handler_errors(monkeypatch, exception, expected_name, expected_status):
    params = {"expression": "DEPAROM V1.0\n1\nq"}
    response = Response()
    client = Mock()

    monkeypatch.setattr(depatech, "keywords_to_response", Mock())
    monkeypatch.setattr(depatech, "should_be_quoted", lambda expression: False)
    monkeypatch.setattr(
        depatech,
        "request_to_options",
        lambda params, options: None,
    )
    monkeypatch.setattr(depatech, "depatech_search", Mock(side_effect=exception))
    monkeypatch.setattr(depatech, "handle_generic_exception", lambda *args: "generic failure")

    with pytest.raises(ServiceError) as exc_info:
        depatech.depatech_published_data_search_handler(response, client, params)
    assert exc_info.value.errors[0]["name"] == expected_name
    assert exc_info.value.status_code == expected_status


def test_search_handler_no_results(monkeypatch):
    params = {"expression": "DEPAROM V1.0\n1\nq"}
    response = Response()
    client = Mock()
    error = NoResultsException("none", data={"numbers": []})

    monkeypatch.setattr(depatech, "keywords_to_response", Mock())
    monkeypatch.setattr(depatech, "should_be_quoted", lambda expression: False)
    monkeypatch.setattr(depatech, "request_to_options", lambda params, options: None)
    monkeypatch.setattr(depatech, "depatech_search", Mock(side_effect=error))

    assert depatech.depatech_published_data_search_handler(response, client, params) == {"numbers": []}
    assert response.status_code == 404


def test_crawl_handler(monkeypatch):
    client = Mock()
    params = {"expression": "pn:EP1", "chunksize": "10"}
    monkeypatch.setattr(depatech, "should_be_quoted", lambda expression: False)
    monkeypatch.setattr(depatech, "depatech_crawl", Mock(return_value="crawl"))

    assert depatech.depatech_published_data_crawl_handler(client, params) == "crawl"

    monkeypatch.setattr(depatech, "depatech_crawl", Mock(side_effect=RuntimeError("failed")))
    with pytest.raises(ServiceError) as exc_info:
        depatech.depatech_published_data_crawl_handler(client, params)
    assert exc_info.value.errors[0]["name"] == "crawl"
