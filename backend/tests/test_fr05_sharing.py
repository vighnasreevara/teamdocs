"""FR-05 Sharing and access control, enforced by the API (not just the UI)."""

import pytest

from app.seed import BOB, CHARLIE
from tests.conftest import ALICE_H, BOB_H, CHARLIE_H, RICH_DOC, create_doc, share


def test_creator_is_owner(client):
    doc = create_doc(client)
    shares = client.get(f"/api/documents/{doc['id']}/shares", headers=ALICE_H).json()
    assert [(s["user"]["email"], s["role"]) for s in shares] == [("alice@teamdocs.dev", "owner")]


def test_owner_grants_access_and_lists_are_split(client):
    doc = create_doc(client)
    res = share(client, doc["id"])
    assert res.status_code == 201
    assert res.json()["created"] is True
    alice = client.get("/api/documents", headers=ALICE_H).json()
    bob = client.get("/api/documents", headers=BOB_H).json()
    assert [d["id"] for d in alice["owned"]] == [doc["id"]] and alice["shared"] == []
    assert bob["owned"] == [] and [d["id"] for d in bob["shared"]] == [doc["id"]]
    assert bob["shared"][0]["owner"]["email"] == "alice@teamdocs.dev"
    assert bob["shared"][0]["role"] == "editor"
    assert alice["owned"][0]["shared_with_count"] == 1


def test_shared_editor_can_open_and_edit_and_owner_sees_change(client):
    doc = create_doc(client)
    share(client, doc["id"])
    assert client.get(f"/api/documents/{doc['id']}", headers=BOB_H).status_code == 200
    res = client.patch(f"/api/documents/{doc['id']}", json={"content": RICH_DOC, "version": 1}, headers=BOB_H)
    assert res.status_code == 200
    seen = client.get(f"/api/documents/{doc['id']}", headers=ALICE_H).json()
    assert seen["content"] == RICH_DOC
    assert seen["updated_by"]["email"] == "bob@teamdocs.dev"


@pytest.mark.parametrize("method,suffix,body", [
    ("get", "", None),
    ("patch", "", {"title": "hacked"}),
    ("patch", "", {"content": RICH_DOC, "version": 1}),
    ("delete", "", None),
    ("get", "/shares", None),
    ("post", "/shares", {"email": "charlie@teamdocs.dev"}),
])
def test_unauthorized_user_gets_404_on_every_route(client, method, suffix, body):
    doc = create_doc(client)
    kwargs = {"headers": CHARLIE_H}
    if body is not None:
        kwargs["json"] = body
    res = client.request(method.upper(), f"/api/documents/{doc['id']}{suffix}", **kwargs)
    assert res.status_code == 404
    # The document is untouched.
    assert client.get(f"/api/documents/{doc['id']}", headers=ALICE_H).json()["title"] == "Q4 plan"


def test_unauthorized_user_does_not_see_document_in_lists(client):
    create_doc(client)
    assert client.get("/api/documents", headers=CHARLIE_H).json() == {"owned": [], "shared": []}


def test_duplicate_share_creates_no_second_record(client):
    doc = create_doc(client)
    share(client, doc["id"])
    again = share(client, doc["id"])
    assert again.status_code == 200 and again.json()["created"] is False
    shares = client.get(f"/api/documents/{doc['id']}/shares", headers=ALICE_H).json()
    assert len(shares) == 2


def test_resharing_with_different_role_updates_role(client):
    doc = create_doc(client)
    share(client, doc["id"], role="viewer")
    res = share(client, doc["id"], role="editor")
    assert res.status_code == 200 and res.json()["role"] == "editor"


def test_email_lookup_is_case_insensitive(client):
    doc = create_doc(client)
    assert share(client, doc["id"], email="  BOB@TeamDocs.dev ").status_code == 201


def test_only_owner_manages_sharing(client):
    doc = create_doc(client)
    share(client, doc["id"])
    res = share(client, doc["id"], email="charlie@teamdocs.dev", headers=BOB_H)
    assert res.status_code == 403
    assert client.patch(f"/api/documents/{doc['id']}/shares/{BOB}", json={"role": "viewer"},
                        headers=BOB_H).status_code == 403
    assert client.delete(f"/api/documents/{doc['id']}/shares/{BOB}", headers=BOB_H).status_code == 403
    assert client.delete(f"/api/documents/{doc['id']}", headers=BOB_H).status_code == 403


def test_collaborator_can_see_who_has_access(client):
    doc = create_doc(client)
    share(client, doc["id"])
    assert client.get(f"/api/documents/{doc['id']}/shares", headers=BOB_H).status_code == 200


def test_share_validation_errors(client):
    doc = create_doc(client)
    assert share(client, doc["id"], email="alice@teamdocs.dev").status_code == 400
    missing = share(client, doc["id"], email="dana@teamdocs.dev")
    assert missing.status_code == 404 and "dana@teamdocs.dev" in missing.json()["detail"]
    assert share(client, doc["id"], email="not-an-email").status_code == 422
    assert share(client, doc["id"], role="owner").status_code == 422


def test_viewer_can_read_but_not_edit(client):
    doc = create_doc(client)
    share(client, doc["id"], role="viewer")
    got = client.get(f"/api/documents/{doc['id']}", headers=BOB_H)
    assert got.status_code == 200 and got.json()["role"] == "viewer"
    res = client.patch(f"/api/documents/{doc['id']}", json={"title": "x"}, headers=BOB_H)
    assert res.status_code == 403
    assert "viewer" in res.json()["detail"]


def test_revoke_removes_access_immediately(client):
    doc = create_doc(client)
    share(client, doc["id"])
    assert client.delete(f"/api/documents/{doc['id']}/shares/{BOB}", headers=ALICE_H).status_code == 204
    assert client.get(f"/api/documents/{doc['id']}", headers=BOB_H).status_code == 404
    assert client.get("/api/documents", headers=BOB_H).json()["shared"] == []


def test_owner_cannot_be_removed_or_demoted(client):
    doc = create_doc(client)
    owner_id = doc["owner"]["id"]
    assert client.delete(f"/api/documents/{doc['id']}/shares/{owner_id}", headers=ALICE_H).status_code == 400
    assert client.patch(f"/api/documents/{doc['id']}/shares/{owner_id}", json={"role": "viewer"},
                        headers=ALICE_H).status_code == 400


def test_change_role_of_non_member_is_404(client):
    doc = create_doc(client)
    res = client.patch(f"/api/documents/{doc['id']}/shares/{CHARLIE}", json={"role": "viewer"}, headers=ALICE_H)
    assert res.status_code == 404
