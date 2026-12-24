# -*- coding: utf-8 -*-
from types import SimpleNamespace
from typing import Any, cast
from unittest.mock import Mock

import pytest
from fastapi import HTTPException
from fastapi.responses import FileResponse, RedirectResponse
from mongoengine.errors import NotUniqueError

from patzilla.navigator import views
from patzilla.util.render.pdf import PdfRendererError, PdfRendererUnavailable


def test_navigator_standalone(monkeypatch):
    page = Mock()
    page.render.return_value = "page"
    request = Mock()

    monkeypatch.setattr(views, "opspdf", lambda request: "pdf")
    assert views.navigator_standalone(request, page, pdf="true") == "pdf"
    assert views.navigator_standalone(request, page) == "page"
    page.render.assert_called_with(views.TEMPLATE_STANDALONE)


def test_navigator_embedded():
    page = Mock()
    page.render.return_value = "page"
    assert views.navigator_embedded(page) == "page"


def test_patentview():
    page = Mock()
    page.render.return_value = "page"
    request = cast(Any, SimpleNamespace(query_params={"mode": "live", "query": "pn=EP1"}))

    assert views.patentview(request, page, "pn", "EP1") == "page"
    payload = page.render.call_args.args[1]
    assert payload["embed_options"]


def test_opspdf(monkeypatch):
    render_pdf = Mock(return_value=b"%PDF")
    monkeypatch.setattr(views, "render_pdf", render_pdf)
    request = cast(
        Any,
        SimpleNamespace(
            query_params={"query": "pn=EP1"},
            url="http://example.org/navigator?query=pn=EP1&pdf=true",
            headers={"Host": "example.org"},
        ),
    )

    response = views.opspdf(request)
    assert response.body == b"%PDF"
    assert response.media_type == "application/pdf"
    assert "ip-navigator-pn=EP1" in response.headers["content-disposition"]
    assert render_pdf.call_args.args[0] == "http://example.org/navigator?query=pn=EP1&mode=print"


def test_opspdf_elmyra_host(monkeypatch):
    render_pdf = Mock(return_value=b"%PDF")
    monkeypatch.setattr(views, "render_pdf", render_pdf)
    request = cast(
        Any,
        SimpleNamespace(
            query_params={},
            url="https://patentsearch.elmyra.de/ops/browser?pdf=true",
            headers={"Host": "patentsearch.elmyra.de"},
        ),
    )

    views.opspdf(request)
    assert render_pdf.call_args.args[0] == "https://patentsearch.elmyra.de/?mode=print"


def test_opspdf_renderer_unavailable(monkeypatch):
    """A missing browser is reported as a service limitation."""
    def render_pdf(url):
        raise PdfRendererUnavailable("Chromium is not installed")

    monkeypatch.setattr(views, "render_pdf", render_pdf)
    request = cast(
        Any,
        SimpleNamespace(
            query_params={},
            url="http://example.org/navigator?pdf=true",
            headers={"Host": "example.org"},
        ),
    )

    with pytest.raises(HTTPException) as ex:
        views.opspdf(request)

    assert ex.value.status_code == 503
    assert ex.value.detail == "Chromium is not installed"


def test_opspdf_renderer_error_bounded(monkeypatch):
    """Internal renderer diagnostics stay out of the public response."""
    def render_pdf(url):
        raise PdfRendererError("navigation failed: internal details")

    monkeypatch.setattr(views, "render_pdf", render_pdf)
    request = cast(
        Any,
        SimpleNamespace(
            query_params={},
            url="http://example.org/navigator?pdf=true",
            headers={"Host": "example.org"},
        ),
    )

    with pytest.raises(HTTPException) as ex:
        views.opspdf(request)

    assert ex.value.status_code == 503
    assert ex.value.detail == "PDF rendering failed"


@pytest.mark.parametrize(
    "label,value",
    [
        ("today", "2024-06-15"),
        ("week", "2024W24"),
        ("month", "2024-06"),
        ("year", "2024"),
    ],
)
def test_navigator_vanity(monkeypatch, label, value):
    monkeypatch.setattr(views, "today_iso", lambda: "2024-06-15")
    monkeypatch.setattr(views, "week_iso", lambda: "2024W24")
    monkeypatch.setattr(views, "month_iso", lambda: "2024-06")
    monkeypatch.setattr(views, "year", lambda: "2024")
    redirect = Mock(return_value="redirect")
    monkeypatch.setattr(views, "get_redirect_query", redirect)

    assert views.navigator_vanity(Mock(), label) == "redirect"
    redirect.assert_called_once()
    if label == "week":
        assert "publicationdate within" in redirect.call_args.args[1]
    else:
        assert value in redirect.call_args.args[1]


def test_navigator_vanity_unknown(monkeypatch):
    redirect = Mock(return_value="redirect")
    monkeypatch.setattr(views, "get_redirect_query", redirect)
    request = Mock()

    assert views.navigator_vanity(request, "unknown") == "redirect"
    redirect.assert_called_once_with(request)


def test_navigator_quick(monkeypatch):
    request = cast(
        Any,
        SimpleNamespace(url=SimpleNamespace(path="/navigator/pn/EP1"), query_params={}),
    )
    monkeypatch.setattr(views, "compute_expression", lambda *args, **kwargs: "pn=EP1")
    redirect = Mock(return_value="redirect")
    monkeypatch.setattr(views, "get_redirect_query", redirect)

    assert views.navigator_quick(request, "pn", "EP1") == "redirect"

    request.url.path = "/static/file.js.map"
    with pytest.raises(HTTPException):
        views.navigator_quick(request, "pn", "EP1", "value2")


def test_compute_expression_simple():
    assert views.compute_expression("country", "EP") == "pn=EP"
    assert views.compute_expression("ic", "G01F-1/84") == "ic=G01F/1/84"
    assert views.compute_expression("pa", "ACME Corp") == 'pa="ACME Corp"'
    assert views.compute_expression("pn", "EP1") == "pn=EP1"


def test_compute_expression_smart_applicant():
    parameters = {"smart": True}
    result = views.compute_expression("applicant", "Alfred H. Schütte GmbH & Co. KG", parameters=parameters)
    assert result.startswith("applicant=")
    assert "GmbH" not in result
    assert "(ü or ue)" in result

    result = views.compute_expression("applicant", "ACME and Example", parameters=parameters)
    assert result.startswith("applicant=")
    assert "A and C and M and E" in result


def test_compute_expression_week_range():
    result = views.compute_expression("pd", "2011W22")
    assert result.startswith("pd within 2011-05-30,2011-06-05")
    assert views.compute_expression("pd", "2011-05-30", "2011-06-05") == (
        "pd within 2011-05-30,2011-06-05"
    )


def test_get_redirect_query():
    request = SimpleNamespace(headers={"Host": "localhost:6543"})
    response = views.get_redirect_query(request, "pn=EP1", {"mode": "list"})
    assert isinstance(response, RedirectResponse)
    assert response.headers["location"] == "?mode=list&query=pn%3DEP1"

    request = SimpleNamespace(headers={"Host": "example.org"})
    response = views.get_redirect_query(request)
    assert response.headers["location"] == "/"


def test_admin_user_create_get():
    page = Mock()
    page.render.side_effect = lambda template, payload: payload
    request = cast(Any, SimpleNamespace(method="GET"))

    payload = views.admin_user_create(request, page, {})
    assert payload["success"] is False
    assert payload["error"] is False


def test_admin_user_create_validation_errors():
    page = Mock()
    page.render.side_effect = lambda template, payload: payload
    request = cast(Any, SimpleNamespace(method="POST"))

    payload = views.admin_user_create(
        request, page, {"fullname": "", "username": "", "password": ""}
    )
    assert payload["error"] is True
    assert "Full name" in payload["error_message"]
    assert "Email address" in payload["error_message"]
    assert "Password" in payload["error_message"]


def test_admin_user_create_success(monkeypatch):
    page = Mock()
    page.render.side_effect = lambda template, payload: payload
    request = cast(Any, SimpleNamespace(method="POST"))
    saved = []

    class FakeUser:
        def __init__(self, **kwargs):
            self.__dict__.update(kwargs)
            saved.append(self)

        def save(self):
            return self

    monkeypatch.setattr(views, "User", FakeUser)

    payload = views.admin_user_create(
        request,
        page,
        {"fullname": "Jane Doe", "username": "JANE@EXAMPLE.ORG", "password": "secret"},
    )
    assert payload["success"] is True
    assert saved[0].username == "jane@example.org"
    assert saved[0].tags == ["trial"]


def test_admin_user_create_duplicate(monkeypatch):
    page = Mock()
    page.render.side_effect = lambda template, payload: payload
    request = cast(Any, SimpleNamespace(method="POST"))

    class FakeUser:
        def __init__(self, **kwargs):
            pass

        def save(self):
            raise NotUniqueError("duplicate")

    monkeypatch.setattr(views, "User", FakeUser)

    payload = views.admin_user_create(
        request,
        page,
        {"fullname": "Jane Doe", "username": "jane@example.org", "password": "secret"},
    )
    assert payload["error"] is True
    assert "User already exists" in payload["error_message"]


def test_help_and_portfolio():
    page = Mock()
    page.render.return_value = "page"
    assert views.help(page) == "page"
    assert views.portfolio(page) == "page"


def test_favicon(monkeypatch):
    monkeypatch.setattr(views.os.path, "isfile", lambda path: True)
    file_response = Mock(return_value="file-response")
    monkeypatch.setattr(views, "FileResponse", file_response)
    assert views.favicon_view() == "file-response"

    monkeypatch.setattr(views.os.path, "isfile", lambda path: False)
    with pytest.raises(HTTPException) as exc_info:
        views.favicon_view()
    assert exc_info.value.status_code == 404
