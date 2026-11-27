"""lxml helpers shared by the interbank messages: a child in its parent's namespace, a path, a copy."""

from __future__ import annotations

from lxml import etree


def root(ns: str) -> etree._Element:
    return etree.Element(f"{{{ns}}}Document", nsmap={None: ns})


def el(parent: etree._Element, tag: str, text: str | None = None, **attrib: str) -> etree._Element:
    node = etree.SubElement(parent, f"{{{etree.QName(parent).namespace}}}{tag}", attrib)
    if text is not None:
        node.text = text
    return node


def path(parent: etree._Element, spec: str, text: str) -> etree._Element:
    *heads, last = spec.split("/")
    for tag in heads:
        parent = el(parent, tag)
    return el(parent, last, text)


def copy(parent: etree._Element, source: etree._Element) -> etree._Element:
    """A deep copy of `source` under `parent`, moved into the parent's namespace."""
    node = el(parent, etree.QName(source).localname, (source.text or "").strip() or None, **source.attrib)
    for child in source:
        copy(node, child)
    return node


def serialise(tree: etree._Element) -> bytes:
    return etree.tostring(tree, xml_declaration=True, encoding="UTF-8", pretty_print=True)
