"""NFR security: the server validates document JSON against the editor schema (review finding #1)."""

import pytest

from tests.conftest import ALICE_H, RICH_DOC, create_doc


def save(client, doc_id, content):
    return client.patch(f"/api/documents/{doc_id}", json={"content": content, "version": 1}, headers=ALICE_H)


@pytest.mark.parametrize("content,phrase", [
    ({"type": "doc", "content": [{"type": "script", "content": [{"type": "text", "text": "x"}]}]},
     "Unsupported content type 'script'"),
    ({"type": "doc", "content": [{"type": "paragraph", "content": [
        {"type": "text", "text": "x", "marks": [{"type": "link", "attrs": {"href": "javascript:alert(1)"}}]}]}]},
     "http, https or mailto"),
    ({"type": "doc", "content": [{"type": "paragraph", "content": [
        {"type": "text", "text": "x", "marks": [{"type": "fontFamily"}]}]}]}, "Unsupported formatting"),
    ({"type": "doc", "content": [{"type": "paragraph", "attrs": {"onclick": "x"}}]}, "unsupported attributes"),
    ({"type": "doc", "content": [{"type": "heading", "attrs": {"level": 9}}]}, "Heading level"),
    ({"type": "doc", "content": [{"type": "text", "text": 5}]}, "must contain text"),
])
def test_invalid_content_rejected(client, content, phrase):
    doc = create_doc(client)
    res = save(client, doc["id"], content)
    assert res.status_code == 422
    assert phrase in res.json()["detail"]


def test_deep_nesting_rejected(client):
    node = {"type": "paragraph"}
    for _ in range(30):
        node = {"type": "blockquote", "content": [node]}
    res = save(client, create_doc(client)["id"], {"type": "doc", "content": [node]})
    assert res.status_code == 422 and "nested too deeply" in res.json()["detail"]


def test_real_editor_output_is_accepted(client):
    """Exactly what Tiptap's getJSON() emits, including null attrs."""
    content = {"type": "doc", "content": [
        {"type": "heading", "attrs": {"textAlign": None, "level": 2}, "content": [{"type": "text", "text": "T"}]},
        {"type": "paragraph", "attrs": {"textAlign": "center"}, "content": [
            {"type": "text", "marks": [{"type": "link", "attrs": {"href": "https://a.dev", "target": "_blank",
                                                                  "rel": "noopener noreferrer nofollow",
                                                                  "class": None}}], "text": "link"},
            {"type": "hardBreak"}]},
        {"type": "orderedList", "attrs": {"start": 1, "type": None}, "content": [
            {"type": "listItem", "content": [{"type": "paragraph", "attrs": {"textAlign": None}}]}]},
        {"type": "codeBlock", "attrs": {"language": None}, "content": [{"type": "text", "text": "x = 1"}]},
        {"type": "horizontalRule"},
    ]}
    assert save(client, create_doc(client)["id"], content).status_code == 200
    assert save(client, create_doc(client)["id"], RICH_DOC).status_code == 200


def test_create_with_invalid_content_rejected(client):
    res = client.post("/api/documents", json={"title": "x", "content": {"type": "doc", "content": [{"type": "iframe"}]}},
                      headers=ALICE_H)
    assert res.status_code == 422
