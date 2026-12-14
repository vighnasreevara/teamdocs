"""FR-03 File upload: .txt/.md become editable documents; bad files get clear errors."""

import pytest

from app import importer
from app.errors import PayloadTooLarge, Unprocessable, UnsupportedMediaType
from tests.conftest import ALICE_H, BOB_H


def upload(client, name, data: bytes, headers=ALICE_H):
    return client.post("/api/documents/import", files={"file": (name, data, "text/plain")}, headers=headers)


# ---- API behaviour --------------------------------------------------------

def test_txt_upload_creates_owned_editable_document(client):
    res = upload(client, "meeting-notes.txt", b"Line one\n\nLine three\n")
    assert res.status_code == 201
    doc = res.json()
    assert doc["title"] == "meeting notes"
    assert doc["role"] == "owner"
    texts = [p.get("content", [{}])[0].get("text") for p in doc["content"]["content"]]
    assert texts == ["Line one", None, "Line three"]
    # It is a normal document: it can be edited and saved.
    res = client.patch(f"/api/documents/{doc['id']}", json={"content": doc["content"], "version": 1},
                       headers=ALICE_H)
    assert res.status_code == 200


def test_md_upload_maps_headings_lists_and_marks(client):
    md = b"# Title\n\nSome **bold** and *italic* text.\n\n- a\n- b\n\n1. first\n2. second\n"
    doc = upload(client, "plan.md", md).json()
    blocks = doc["content"]["content"]
    assert [b["type"] for b in blocks] == ["heading", "paragraph", "bulletList", "orderedList"]
    assert blocks[0]["attrs"]["level"] == 1
    marks = [m["type"] for n in blocks[1]["content"] for m in n.get("marks", [])]
    assert marks == ["bold", "italic"]
    assert len(blocks[2]["content"]) == 2 and len(blocks[3]["content"]) == 2


def test_imported_document_appears_in_my_documents(client):
    upload(client, "notes.txt", b"hello")
    owned = client.get("/api/documents", headers=ALICE_H).json()["owned"]
    assert [d["title"] for d in owned] == ["notes"]
    assert client.get("/api/documents", headers=BOB_H).json()["owned"] == []


@pytest.mark.parametrize("name,data,status,phrase", [
    ("report.pdf", b"%PDF-1.4", 415, ".txt, .md or .docx"),
    ("noext", b"hello", 415, "Unsupported"),
    ("big.txt", b"a" * 1_000_001, 413, "too large"),
    ("latin1.txt", "caf\xe9".encode("latin-1"), 422, "UTF-8"),
    ("empty.txt", b"  \n\n ", 422, "empty"),
    ("binary.txt", b"abc\x00def", 422, "binary"),
])
def test_invalid_uploads_rejected_with_clear_message(client, name, data, status, phrase):
    res = upload(client, name, data)
    assert res.status_code == status
    assert phrase in res.json()["detail"]
    assert client.get("/api/documents", headers=ALICE_H).json()["owned"] == []


def test_upload_requires_user(client):
    assert upload(client, "a.txt", b"hi", headers={}).status_code == 401


# ---- converter units ------------------------------------------------------

def test_html_in_upload_stays_literal_text():
    doc = importer.markdown_to_doc("<script>alert(1)</script>")
    node = doc["content"][0]["content"][0]
    assert node == {"type": "text", "text": "<script>alert(1)</script>"}


def test_utf8_bom_and_crlf_handled():
    text = importer.decode_upload("a.txt", b"\xef\xbb\xbfhi\r\nthere", 1000)
    assert text == "hi\nthere"


def test_ordered_list_keeps_start_number():
    doc = importer.markdown_to_doc("3. three\n4. four")
    assert doc["content"][0]["attrs"] == {"start": 3}


def test_unclosed_markers_stay_plain():
    nodes = importer.parse_inline("2 * 3 = 6 and **not bold")
    assert all("marks" not in n for n in nodes)
    assert "".join(n["text"] for n in nodes) == "2 * 3 = 6 and **not bold"


def test_snake_case_words_not_italicized():
    nodes = importer.parse_inline("use my_var_name here")
    assert all("marks" not in n for n in nodes)


def test_title_from_filename():
    assert importer.title_from_filename("Q4_planning-notes.md") == "Q4 planning notes"
    assert importer.title_from_filename("") == "Imported document"
    assert importer.title_from_filename("   .md") == "Imported document"


def test_decode_errors_are_typed():
    with pytest.raises(UnsupportedMediaType):
        importer.check_upload("x.pdf", b"%PDF")
    with pytest.raises(PayloadTooLarge):
        importer.check_upload("x.txt", b"a" * 1_000_001)
    with pytest.raises(PayloadTooLarge):
        importer.decode_upload("x.txt", b"aaaa", 3)
    with pytest.raises(Unprocessable):
        importer.decode_upload("x.txt", b"\xff\xfe", 100)
