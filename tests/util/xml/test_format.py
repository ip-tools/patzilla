# -*- coding: utf-8 -*-
from lxml import etree

from patzilla.util.xml.format import BadgerFishNoNamespace, compact_print, etree_indent, pretty_print


def test_pretty_print_nested_xml():
    payload = b"<root><item><name>one</name><value>1</value></item><item><name>two</name></item></root>"
    result = pretty_print(payload)

    assert result.startswith(b"<root>")
    assert b"\n    <item>" in result
    assert b"\n        <name>one</name>" in result
    assert b"<name>two</name>" in result
    assert not result.endswith(b"\n")

    # The output is valid XML, too.
    etree.fromstring(result)


def test_pretty_print_handles_existing_text_and_tail():
    payload = b"<root>text<item>value</item>tail</root>"
    result = pretty_print(payload)
    assert b"text" in result
    assert b"tail" in result


def test_etree_indent_simple_element():
    root = etree.fromstring(b"<root><child/></root>")
    etree_indent(root)
    assert root.text == "\n    "
    assert root[0].tail == "\n"


def test_compact_print_removes_whitespace():
    payload = b"<root>\n  <item> one </item>\n</root>"
    result = compact_print(payload)
    assert b"\n" not in result
    assert result == b"<root><item> one </item></root>"


def test_badgerfish_no_namespace():
    payload = b"""<ns:root xmlns:ns="urn:example"><ns:child attr="value">content</ns:child></ns:root>"""
    root = etree.fromstring(payload)
    data = BadgerFishNoNamespace().data(root)
    assert data == {"root": {"child": {"@attr": "value", "$": "content"}}}


def test_badgerfish_no_namespace_ignores_non_string_tags():
    root = etree.fromstring(b"<root><!-- comment --><child>value</child></root>")
    data = BadgerFishNoNamespace().data(root)
    assert data["root"]["child"]["$"] == "value"
