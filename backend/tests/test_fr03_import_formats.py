"""FR-03 (continued): Markdown edge cases and .docx import, as flagged by the independent review."""

import io
import zipfile

import pytest

from app import importer
from app.content import validate_document
from tests.conftest import ALICE_H


def upload(client, name, data: bytes):
    return client.post("/api/documents/import", files={"file": (name, data, "application/octet-stream")},
                       headers=ALICE_H)


# ---- Markdown -------------------------------------------------------------

def test_fenced_code_is_not_parsed_as_markdown():
    doc = importer.markdown_to_doc("```python\n# not a heading\n- not a list\n```\nafter")
    code, para = doc["content"]
    assert code == {"type": "codeBlock", "attrs": {"language": "python"},
                    "content": [{"type": "text", "text": "# not a heading\n- not a list"}]}
    assert para["content"][0]["text"] == "after"


def test_nested_lists_keep_their_structure():
    doc = importer.markdown_to_doc("- a\n  - a1\n  - a2\n- b\n  1. b1")
    top = doc["content"][0]
    assert top["type"] == "bulletList" and len(top["content"]) == 2
    nested = top["content"][0]["content"][1]
    assert nested["type"] == "bulletList" and len(nested["content"]) == 2
    assert top["content"][1]["content"][1]["type"] == "orderedList"
    validate_document(doc)


def test_switching_list_kind_starts_a_new_list():
    doc = importer.markdown_to_doc("- a\n1. b")
    assert [b["type"] for b in doc["content"]] == ["bulletList", "orderedList"]


def test_quote_rule_and_links():
    doc = importer.markdown_to_doc("> quoted **bold**\n\n---\n\nSee [docs](https://example.com) and "
                                   "[bad](javascript:alert(1)).")
    quote, rule, para = doc["content"]
    assert quote["type"] == "blockquote" and quote["content"][0]["content"][1]["marks"] == [{"type": "bold"}]
    assert rule == {"type": "horizontalRule"}
    link = next(n for n in para["content"] if n.get("marks"))
    assert link == {"type": "text", "text": "docs", "marks": [{"type": "link", "attrs": {"href": "https://example.com"}}]}
    assert any("javascript:alert(1)" in n["text"] for n in para["content"] if "marks" not in n)
    validate_document(doc)


def test_inline_code_and_strike():
    nodes = importer.parse_inline("run `npm test` ~~now~~")
    assert {"type": "text", "text": "npm test", "marks": [{"type": "code"}]} in nodes
    assert {"type": "text", "text": "now", "marks": [{"type": "strike"}]} in nodes


def test_soft_wrapped_lines_join_into_one_paragraph():
    doc = importer.markdown_to_doc("first line\nsecond line\n\nnext paragraph")
    assert [p["content"][0]["text"] for p in doc["content"]] == ["first line second line", "next paragraph"]


# ---- .docx ----------------------------------------------------------------

W = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'


def make_docx(body_xml: str, extra: dict[str, bytes] | None = None) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml",
                   '<?xml version="1.0"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
                   '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
                   '<Default Extension="xml" ContentType="application/xml"/>'
                   '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-'
                   'officedocument.wordprocessingml.document.main+xml"/></Types>')
        z.writestr("_rels/.rels",
                   '<?xml version="1.0"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/'
                   'relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/'
                   'officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/></Relationships>')
        z.writestr("word/document.xml", f'<?xml version="1.0"?><w:document {W}><w:body>{body_xml}</w:body></w:document>')
        for name, data in (extra or {}).items():
            z.writestr(name, data)
    return buf.getvalue()


def para(text, style=None, bold=False, italic=False):
    ppr = f'<w:pPr><w:pStyle w:val="{style}"/></w:pPr>' if style else ""
    rpr = "<w:rPr>" + ("<w:b/>" if bold else "") + ("<w:i/>" if italic else "") + "</w:rPr>"
    return f'<w:p>{ppr}<w:r>{rpr}<w:t xml:space="preserve">{text}</w:t></w:r></w:p>'


def test_docx_headings_paragraphs_and_marks(client):
    body = para("Project brief", "Heading1") + para("Plain intro") + para("Key point", bold=True) + para("aside", italic=True)
    res = upload(client, "Brief.docx", make_docx(body))
    assert res.status_code == 201, res.text
    doc = res.json()
    blocks = doc["content"]["content"]
    assert doc["title"] == "Brief"
    assert blocks[0] == {"type": "heading", "attrs": {"level": 1}, "content": [{"type": "text", "text": "Project brief"}]}
    assert blocks[1]["content"][0]["text"] == "Plain intro"
    assert blocks[2]["content"][0]["marks"] == [{"type": "bold"}]
    assert blocks[3]["content"][0]["marks"] == [{"type": "italic"}]


def test_html_converter_handles_lists_links_and_drops_scripts():
    doc = importer.html_to_doc('<ul><li>one</li><li>two<ol><li>inner</li></ol></li></ul>'
                               '<p><a href="https://x.dev">site</a> <a href="javascript:1">bad</a></p>'
                               '<script>alert(1)</script>')
    lst, p = doc["content"]
    assert lst["type"] == "bulletList" and len(lst["content"]) == 2
    assert lst["content"][1]["content"][1]["type"] == "orderedList"
    assert p["content"][0]["marks"] == [{"type": "link", "attrs": {"href": "https://x.dev"}}]
    assert "marks" not in p["content"][2]  # unsafe link kept as plain text
    assert "alert" not in str(doc)
    validate_document(doc)


@pytest.mark.parametrize("data,phrase", [
    (b"not a zip at all", "valid Word"),
    (make_docx(""), "no text"),
])
def test_invalid_docx_rejected(client, data, phrase):
    res = upload(client, "bad.docx", data)
    assert res.status_code == 422
    assert phrase in res.json()["detail"]


def test_docx_zip_bomb_rejected(client):
    bomb = make_docx(para("hi"), {"word/media/huge.bin": b"\0" * 26_000_000})
    assert len(bomb) < 5_000_000  # small on the wire
    res = upload(client, "bomb.docx", bomb)
    assert res.status_code == 422
    assert "too large when unpacked" in res.json()["detail"]


def test_docx_size_limit_is_5mb(client):
    res = upload(client, "big.docx", b"PK" + b"\0" * 5_000_001)
    assert res.status_code == 413
    assert "5 MB" in res.json()["detail"]
