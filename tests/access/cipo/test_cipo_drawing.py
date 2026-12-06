# -*- coding: utf-8 -*-
from types import SimpleNamespace
from unittest.mock import Mock

from patzilla.access.cipo import drawing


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


def test_get_first_drawing_url_without_drawings_link(monkeypatch):
    monkeypatch.setattr(drawing, "fetch_document_index", lambda patent: "<html>no links</html>")
    assert drawing.get_first_drawing_url({"kind": "A", "number": "141597"}) is None


def test_get_first_drawing_url_without_image(monkeypatch):
    monkeypatch.setattr(
        drawing, "fetch_document_index", lambda patent: '<a href="/drawings">Drawings</a>'
    )
    monkeypatch.setattr(drawing, "fetch_images_index", lambda url: "<html>no images</html>")
    assert drawing.get_first_drawing_url({"kind": "A", "number": "141597"}) is None


def test_fetch_first_drawing_success(monkeypatch):
    monkeypatch.setattr(drawing, "get_first_drawing_url", lambda patent: "https://images.example/1.gif")
    response = SimpleNamespace(status_code=200, content=b"GIF89a")
    monkeypatch.setattr(drawing.requests, "get", Mock(return_value=response))

    assert drawing.fetch_first_drawing({"number": "141597"}) == b"GIF89a"
    drawing.requests.get.assert_called_once_with("https://images.example/1.gif")


def test_fetch_first_drawing_http_error(monkeypatch):
    monkeypatch.setattr(drawing, "get_first_drawing_url", lambda patent: "https://images.example/1.gif")
    monkeypatch.setattr(drawing.requests, "get", Mock(return_value=SimpleNamespace(status_code=404)))
    assert drawing.fetch_first_drawing({"number": "141597"}) is None


def test_fetch_first_drawing_no_url(monkeypatch):
    monkeypatch.setattr(drawing, "get_first_drawing_url", lambda patent: None)
    get = Mock()
    monkeypatch.setattr(drawing.requests, "get", get)
    assert drawing.fetch_first_drawing({"number": "141597"}) is None
    get.assert_not_called()


def test_fetch_document_index(monkeypatch):
    get = Mock(return_value=SimpleNamespace(status_code=200, text="<html/>"))
    monkeypatch.setattr(drawing.requests, "get", get)

    assert drawing.fetch_document_index({"number": "141597"}) == "<html/>"
    get.assert_called_once_with(
        "https://brevets-patents.ic.gc.ca/opic-cipo/cpd/eng/patent/141597/summary.html"
    )

    monkeypatch.setattr(drawing.requests, "get", Mock(return_value=SimpleNamespace(status_code=500)))
    assert drawing.fetch_document_index({"number": "141597"}) is None


def test_fetch_images_index(monkeypatch):
    monkeypatch.setattr(drawing.requests, "get", Mock(return_value=SimpleNamespace(status_code=200, text="<html/>")))
    assert drawing.fetch_images_index("https://images.example") == "<html/>"

    monkeypatch.setattr(drawing.requests, "get", Mock(return_value=SimpleNamespace(status_code=404)))
    assert drawing.fetch_images_index("https://images.example") is None
