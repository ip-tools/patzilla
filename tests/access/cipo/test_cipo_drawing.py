# -*- coding: utf-8 -*-
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from starlette.exceptions import HTTPException

from patzilla.access.cipo import drawing


RATE_LIMIT_PAGE = (
    "<html><body><h1>Too many requests (Error 429)</h1>"
    "<p>We're sorry you ended up here. Sometimes a page gets moved or deleted.</p>"
    "</body></html>"
)


def make_response(status_code=200, text="", content=b"", headers=None):
    return SimpleNamespace(
        status_code=status_code,
        text=text,
        content=content,
        headers=headers or {},
    )


def test_get_first_drawing_url_industrial_design():
    url = drawing.get_first_drawing_url({"kind": "S", "number": "140249"})
    assert url == (
        "https://www.ic.gc.ca/cgi-bin/sc_mrksv/cipo/ind-design/getImage.pl"
        "?appNum=140249&extension=0&imageType=1&order=1&rotation=0&imageBrand=Application"
    )


def test_get_first_drawing_url_patent(monkeypatch):
    document_index = '<html><a href="/opic-cipo/cpd/eng/patent/141597/drawings.html">Drawings</a></html>'
    images_index = (
        '<html><img src="/opic-cipo/cpd/page/141597_20130713_drawings_page1_scale25_rotate0.gif'
        '?page=3&amp;section=drawings" /></html>'
    )
    monkeypatch.setattr(drawing, "fetch_document_index", lambda patent: document_index)
    monkeypatch.setattr(drawing, "fetch_images_index", lambda url: images_index)

    url = drawing.get_first_drawing_url({"kind": "A", "number": "141597"})
    assert url == (
        "https://brevets-patents.ic.gc.ca/opic-cipo/cpd/page/141597_20130713_drawings_page1_scale25_rotate0.gif"
        "?page=3&section=drawings"
    )


def test_get_first_drawing_url_without_document_index(monkeypatch):
    monkeypatch.setattr(drawing, "fetch_document_index", lambda patent: None)
    assert drawing.get_first_drawing_url({"kind": "A", "number": "141597"}) is None


def test_get_first_drawing_url_without_drawings_link(monkeypatch):
    monkeypatch.setattr(drawing, "fetch_document_index", lambda patent: "<html>no links</html>")
    assert drawing.get_first_drawing_url({"kind": "A", "number": "141597"}) is None


def test_get_first_drawing_url_without_images_index(monkeypatch):
    monkeypatch.setattr(
        drawing, "fetch_document_index", lambda patent: '<a href="/drawings">Drawings</a>'
    )
    monkeypatch.setattr(drawing, "fetch_images_index", lambda url: None)
    assert drawing.get_first_drawing_url({"kind": "A", "number": "141597"}) is None


def test_get_first_drawing_url_without_image(monkeypatch):
    monkeypatch.setattr(
        drawing, "fetch_document_index", lambda patent: '<a href="/drawings">Drawings</a>'
    )
    monkeypatch.setattr(drawing, "fetch_images_index", lambda url: "<html>no images</html>")
    assert drawing.get_first_drawing_url({"kind": "A", "number": "141597"}) is None


def test_check_cipo_rate_limit_http_status():
    with pytest.raises(HTTPException) as exc_info:
        drawing.check_cipo_rate_limit(make_response(status_code=429))

    assert exc_info.value.status_code == 503
    assert exc_info.value.detail == "CIPO rate limit reached"
    assert exc_info.value.headers == {"Cache-Control": "no-store"}


def test_check_cipo_rate_limit_by_content_type():
    response = make_response(text=RATE_LIMIT_PAGE, headers={"Content-Type": "text/html; charset=utf-8"})

    with pytest.raises(HTTPException) as exc_info:
        drawing.check_cipo_rate_limit(response)

    assert exc_info.value.status_code == 503


def test_check_cipo_rate_limit_with_expect_html():
    with pytest.raises(HTTPException) as exc_info:
        drawing.check_cipo_rate_limit(make_response(text=RATE_LIMIT_PAGE), expect_html=True)

    assert exc_info.value.status_code == 503


def test_check_cipo_rate_limit_without_content_type():
    with pytest.raises(HTTPException) as exc_info:
        drawing.check_cipo_rate_limit(make_response(text=RATE_LIMIT_PAGE))

    assert exc_info.value.status_code == 503


def test_check_cipo_rate_limit_ignores_non_html_response():
    drawing.check_cipo_rate_limit(
        make_response(text=RATE_LIMIT_PAGE, headers={"Content-Type": "application/json"})
    )


def test_fetch_first_drawing_success(monkeypatch):
    monkeypatch.setattr(drawing, "get_first_drawing_url", lambda patent: "https://images.example/1.gif")
    response = make_response(content=b"GIF89a")
    get = Mock(return_value=response)
    monkeypatch.setattr(drawing.requests, "get", get)

    assert drawing.fetch_first_drawing({"number": "141597"}) == b"GIF89a"
    get.assert_called_once_with("https://images.example/1.gif")


def test_fetch_first_drawing_http_error(monkeypatch):
    monkeypatch.setattr(drawing, "get_first_drawing_url", lambda patent: "https://images.example/1.gif")
    monkeypatch.setattr(drawing.requests, "get", Mock(return_value=make_response(status_code=404)))
    assert drawing.fetch_first_drawing({"number": "141597"}) is None


def test_fetch_first_drawing_upstream_error(monkeypatch):
    monkeypatch.setattr(drawing, "get_first_drawing_url", lambda patent: "https://images.example/1.gif")
    monkeypatch.setattr(drawing.requests, "get", Mock(return_value=make_response(status_code=500)))

    with pytest.raises(HTTPException) as exc_info:
        drawing.fetch_first_drawing({"number": "141597"})
    assert exc_info.value.status_code == 503


def test_fetch_first_drawing_rate_limit(monkeypatch):
    monkeypatch.setattr(drawing, "get_first_drawing_url", lambda patent: "https://images.example/1.gif")
    monkeypatch.setattr(drawing.requests, "get", Mock(return_value=make_response(status_code=429)))

    with pytest.raises(HTTPException) as exc_info:
        drawing.fetch_first_drawing({"number": "141597"})
    assert exc_info.value.status_code == 503


def test_fetch_first_drawing_rate_limit_page_in_document_index(monkeypatch):
    response = make_response(text=RATE_LIMIT_PAGE, headers={"Content-Type": "text/html"})
    monkeypatch.setattr(drawing.requests, "get", Mock(return_value=response))

    with pytest.raises(HTTPException) as exc_info:
        drawing.fetch_first_drawing({"kind": "A", "number": "13774"})
    assert exc_info.value.status_code == 503


def test_fetch_first_drawing_rate_limit_page(monkeypatch):
    monkeypatch.setattr(drawing, "get_first_drawing_url", lambda patent: "https://images.example/1.gif")
    response = make_response(text=RATE_LIMIT_PAGE, headers={"Content-Type": "text/html"})
    monkeypatch.setattr(drawing.requests, "get", Mock(return_value=response))

    with pytest.raises(HTTPException) as exc_info:
        drawing.fetch_first_drawing({"number": "141597"})
    assert exc_info.value.status_code == 503


def test_fetch_first_drawing_no_url(monkeypatch):
    monkeypatch.setattr(drawing, "get_first_drawing_url", lambda patent: None)
    get = Mock()
    monkeypatch.setattr(drawing.requests, "get", get)
    assert drawing.fetch_first_drawing({"number": "141597"}) is None
    get.assert_not_called()


def test_fetch_document_index(monkeypatch):
    get = Mock(return_value=make_response(text="<html/>"))
    monkeypatch.setattr(drawing.requests, "get", get)

    assert drawing.fetch_document_index({"number": "141597"}) == "<html/>"
    get.assert_called_once_with(
        "https://brevets-patents.ic.gc.ca/opic-cipo/cpd/eng/patent/141597/summary.html"
    )


def test_fetch_document_index_not_found(monkeypatch):
    monkeypatch.setattr(drawing.requests, "get", Mock(return_value=make_response(status_code=404)))
    assert drawing.fetch_document_index({"number": "141597"}) is None


def test_fetch_document_index_upstream_error(monkeypatch):
    monkeypatch.setattr(drawing.requests, "get", Mock(return_value=make_response(status_code=500)))

    with pytest.raises(HTTPException) as exc_info:
        drawing.fetch_document_index({"number": "141597"})
    assert exc_info.value.status_code == 503


def test_fetch_document_index_rate_limit(monkeypatch):
    monkeypatch.setattr(drawing.requests, "get", Mock(return_value=make_response(status_code=429)))

    with pytest.raises(HTTPException) as exc_info:
        drawing.fetch_document_index({"number": "141597"})
    assert exc_info.value.status_code == 503


def test_fetch_document_index_rate_limit_page(monkeypatch):
    response = make_response(text=RATE_LIMIT_PAGE, headers={"Content-Type": "text/html"})
    monkeypatch.setattr(drawing.requests, "get", Mock(return_value=response))

    with pytest.raises(HTTPException) as exc_info:
        drawing.fetch_document_index({"number": "13774"})
    assert exc_info.value.status_code == 503


def test_fetch_images_index(monkeypatch):
    get = Mock(return_value=make_response(text="<html/>"))
    monkeypatch.setattr(drawing.requests, "get", get)
    assert drawing.fetch_images_index("https://images.example") == "<html/>"
    get.assert_called_once_with("https://images.example")


def test_fetch_images_index_not_found(monkeypatch):
    monkeypatch.setattr(drawing.requests, "get", Mock(return_value=make_response(status_code=404)))
    assert drawing.fetch_images_index("https://images.example") is None


def test_fetch_images_index_upstream_error(monkeypatch):
    monkeypatch.setattr(drawing.requests, "get", Mock(return_value=make_response(status_code=502)))

    with pytest.raises(HTTPException) as exc_info:
        drawing.fetch_images_index("https://images.example")
    assert exc_info.value.status_code == 503


def test_fetch_images_index_rate_limit(monkeypatch):
    monkeypatch.setattr(drawing.requests, "get", Mock(return_value=make_response(status_code=429)))

    with pytest.raises(HTTPException) as exc_info:
        drawing.fetch_images_index("https://images.example")
    assert exc_info.value.status_code == 503
