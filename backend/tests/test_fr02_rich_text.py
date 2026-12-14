"""FR-02 Rich text: formatting survives a save/reopen round trip; malformed content is rejected."""

import copy

from tests.conftest import ALICE_H, RICH_DOC, create_doc

FORMATS = {"bold", "italic", "underline"}


def _walk(node):
    yield node
    for child in node.get("content", []):
        yield from _walk(child)


def test_every_required_format_round_trips(client):
    doc = create_doc(client)
    client.patch(f"/api/documents/{doc['id']}", json={"content": RICH_DOC, "version": 1}, headers=ALICE_H)
    saved = client.get(f"/api/documents/{doc['id']}", headers=ALICE_H).json()["content"]
    nodes = list(_walk(saved))
    marks = {m["type"] for n in nodes for m in n.get("marks", [])}
    types = {n["type"] for n in nodes}
    levels = {n["attrs"]["level"] for n in nodes if n["type"] == "heading"}
    assert FORMATS <= marks
    assert {"bulletList", "orderedList", "heading"} <= types
    assert levels == {1, 2}


def test_unicode_and_emoji_survive(client):
    doc = create_doc(client)
    content = copy.deepcopy(RICH_DOC)
    content["content"].append({"type": "paragraph", "content": [{"type": "text", "text": "héllo 世界 🚀"}]})
    client.patch(f"/api/documents/{doc['id']}", json={"content": content, "version": 1}, headers=ALICE_H)
    assert client.get(f"/api/documents/{doc['id']}", headers=ALICE_H).json()["content"] == content


def test_non_document_json_rejected(client):
    doc = create_doc(client)
    for bad in ({"type": "paragraph"}, {"hello": "world"}, {"type": "doc", "content": "text"}):
        res = client.patch(f"/api/documents/{doc['id']}", json={"content": bad, "version": 1}, headers=ALICE_H)
        assert res.status_code == 422, bad


def test_oversized_document_rejected(client):
    doc = create_doc(client)
    huge = {"type": "doc", "content": [{"type": "paragraph", "content": [{"type": "text", "text": "x" * 2_100_000}]}]}
    res = client.patch(f"/api/documents/{doc['id']}", json={"content": huge, "version": 1}, headers=ALICE_H)
    assert res.status_code == 422
    assert "too large" in res.json()["detail"]
