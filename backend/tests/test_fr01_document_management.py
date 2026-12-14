"""FR-01 Document management: create, rename, open, edit, save, reopen, delete."""

from tests.conftest import ALICE_H, RICH_DOC, create_doc


def test_create_blank_document_defaults(client):
    res = client.post("/api/documents", json={}, headers=ALICE_H)
    assert res.status_code == 201
    doc = res.json()
    assert doc["title"] == "Untitled document"
    assert doc["role"] == "owner"
    assert doc["version"] == 1
    assert doc["content"]["type"] == "doc"
    assert doc["owner"]["email"] == "alice@teamdocs.dev"


def test_create_with_title_trims_whitespace(client):
    doc = create_doc(client, title="   Roadmap \n 2027  ")
    assert doc["title"] == "Roadmap 2027"


def test_rename_document(client):
    doc = create_doc(client)
    res = client.patch(f"/api/documents/{doc['id']}", json={"title": "Q4 plan v2"}, headers=ALICE_H)
    assert res.status_code == 200
    assert res.json()["title"] == "Q4 plan v2"
    assert client.get(f"/api/documents/{doc['id']}", headers=ALICE_H).json()["title"] == "Q4 plan v2"


def test_rename_does_not_bump_content_version(client):
    """A title change must not make an in-flight content save look stale."""
    doc = create_doc(client)
    client.patch(f"/api/documents/{doc['id']}", json={"title": "Renamed"}, headers=ALICE_H)
    res = client.patch(f"/api/documents/{doc['id']}", json={"content": RICH_DOC, "version": 1}, headers=ALICE_H)
    assert res.status_code == 200


def test_rename_rejects_empty_and_too_long_titles(client):
    doc = create_doc(client)
    assert client.patch(f"/api/documents/{doc['id']}", json={"title": "   "}, headers=ALICE_H).status_code == 422
    long = client.patch(f"/api/documents/{doc['id']}", json={"title": "x" * 201}, headers=ALICE_H)
    assert long.status_code == 422
    assert "200" in long.json()["detail"]


def test_edit_save_and_reopen_returns_same_content(client):
    doc = create_doc(client)
    res = client.patch(f"/api/documents/{doc['id']}", json={"content": RICH_DOC, "version": 1}, headers=ALICE_H)
    assert res.status_code == 200
    assert res.json()["version"] == 2
    reopened = client.get(f"/api/documents/{doc['id']}", headers=ALICE_H).json()
    assert reopened["content"] == RICH_DOC
    assert reopened["version"] == 2


def test_save_requires_version(client):
    doc = create_doc(client)
    res = client.patch(f"/api/documents/{doc['id']}", json={"content": RICH_DOC}, headers=ALICE_H)
    assert res.status_code == 422
    assert "version" in res.json()["detail"]


def test_empty_patch_rejected(client):
    doc = create_doc(client)
    assert client.patch(f"/api/documents/{doc['id']}", json={}, headers=ALICE_H).status_code == 422


def test_list_is_most_recently_updated_first(client):
    a = create_doc(client, title="A")
    create_doc(client, title="B")
    client.patch(f"/api/documents/{a['id']}", json={"title": "A edited"}, headers=ALICE_H)
    titles = [d["title"] for d in client.get("/api/documents", headers=ALICE_H).json()["owned"]]
    assert titles == ["A edited", "B"]


def test_owner_can_delete_document(client):
    doc = create_doc(client)
    assert client.delete(f"/api/documents/{doc['id']}", headers=ALICE_H).status_code == 204
    assert client.get(f"/api/documents/{doc['id']}", headers=ALICE_H).status_code == 404


def test_unknown_document_is_404(client):
    assert client.get("/api/documents/does-not-exist", headers=ALICE_H).status_code == 404
