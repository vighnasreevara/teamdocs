"""Server-side validation of Tiptap/ProseMirror document JSON.

The editor's schema is enforced in the browser, but the API must not trust the
client: a crafted request could store unknown node types (which can break the
editor for every collaborator) or `javascript:` links. Every stored document
must pass `validate_document`.
"""

from __future__ import annotations

import json
from urllib.parse import urlparse

MAX_CONTENT_BYTES = 2_000_000
MAX_DEPTH = 24
SAFE_LINK_SCHEMES = {"http", "https", "mailto"}

# node type -> allowed attribute keys (values are checked where it matters)
NODES: dict[str, set[str]] = {
    "doc": set(),
    "paragraph": {"textAlign"},
    "heading": {"level", "textAlign"},
    "text": set(),
    "bulletList": set(),
    "orderedList": {"start", "type"},
    "listItem": set(),
    "hardBreak": set(),
    "blockquote": set(),
    "horizontalRule": set(),
    "codeBlock": {"language"},
}
MARKS: dict[str, set[str]] = {
    "bold": set(),
    "italic": set(),
    "underline": set(),
    "strike": set(),
    "code": set(),
    "link": {"href", "target", "rel", "class", "title"},
}
TEXT_ALIGN = {None, "left", "center", "right", "justify"}


class InvalidContent(ValueError):
    pass


def is_safe_href(href: object) -> bool:
    if not isinstance(href, str) or not href.strip():
        return False
    scheme = urlparse(href.strip()).scheme.lower()
    return scheme in SAFE_LINK_SCHEMES


def _check_attrs(kind: str, name: str, attrs: object, allowed: set[str]) -> dict:
    if attrs is None:
        return {}
    if not isinstance(attrs, dict):
        raise InvalidContent(f"{kind} '{name}' has invalid attrs.")
    unknown = set(attrs) - allowed
    if unknown:
        raise InvalidContent(f"{kind} '{name}' has unsupported attributes: {', '.join(sorted(unknown))}.")
    return attrs


def _check_node(node: object, depth: int) -> None:
    if depth > MAX_DEPTH:
        raise InvalidContent("Document is nested too deeply.")
    if not isinstance(node, dict):
        raise InvalidContent("Every node must be an object.")
    ntype = node.get("type")
    if ntype not in NODES:
        raise InvalidContent(f"Unsupported content type '{ntype}'.")
    attrs = _check_attrs("Node", ntype, node.get("attrs"), NODES[ntype])
    if "textAlign" in attrs and attrs["textAlign"] not in TEXT_ALIGN:
        raise InvalidContent("Unsupported text alignment.")
    if ntype == "heading" and attrs.get("level") not in (1, 2, 3, 4, 5, 6):
        raise InvalidContent("Heading level must be between 1 and 6.")
    if ntype == "text":
        if not isinstance(node.get("text"), str):
            raise InvalidContent("Text nodes must contain text.")
        marks = node.get("marks") or []
        if not isinstance(marks, list):
            raise InvalidContent("Marks must be a list.")
        for mark in marks:
            if not isinstance(mark, dict) or mark.get("type") not in MARKS:
                raise InvalidContent(f"Unsupported formatting '{mark.get('type') if isinstance(mark, dict) else mark}'.")
            mattrs = _check_attrs("Mark", mark["type"], mark.get("attrs"), MARKS[mark["type"]])
            if mark["type"] == "link" and not is_safe_href(mattrs.get("href")):
                raise InvalidContent("Links must use http, https or mailto.")
        if "content" in node:
            raise InvalidContent("Text nodes cannot have children.")
        return
    if "marks" in node and ntype != "text":
        raise InvalidContent(f"Node '{ntype}' cannot have marks.")
    children = node.get("content", [])
    if not isinstance(children, list):
        raise InvalidContent("Node content must be a list.")
    for child in children:
        _check_node(child, depth + 1)


def validate_document(value: object) -> dict:
    if not isinstance(value, dict) or value.get("type") != "doc":
        raise InvalidContent('Content must be a Tiptap document: {"type": "doc", "content": [...]}.')
    if len(json.dumps(value, separators=(",", ":"))) > MAX_CONTENT_BYTES:
        raise InvalidContent("Document is too large (limit is about 2 MB).")
    _check_node(value, 0)
    return value
