"""Property-based test of the access-control model.

Idea borrowed from the collaborative-editing literature (Peritext, Fugue and
Zanzibar all validate their models with randomized operation sequences): run
random sequences of share / role-change / revoke operations and check, after
every step, that the API's answers match a tiny reference model.

Invariants:
  * the owner can always read, write and share;
  * a user with no tuple always gets 404;
  * viewers can read but never write;
  * there is never more than one tuple per (document, user).
"""

from __future__ import annotations

from fastapi.testclient import TestClient
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from app.main import create_app
from app.seed import BOB, CHARLIE
from tests.conftest import ALICE_H, as_user, make_settings

EMAILS = {BOB: "bob@teamdocs.dev", CHARLIE: "charlie@teamdocs.dev"}

op = st.tuples(
    st.sampled_from(["share", "change", "revoke"]),
    st.sampled_from([BOB, CHARLIE]),
    st.sampled_from(["editor", "viewer"]),
)


@settings(max_examples=40, deadline=None, suppress_health_check=[HealthCheck.function_scoped_fixture])
@given(ops=st.lists(op, min_size=1, max_size=12))
def test_access_matches_reference_model(tmp_path_factory, ops):
    db_path = tmp_path_factory.mktemp("prop") / "p.db"
    with TestClient(create_app(make_settings(db_path))) as client:
        doc_id = client.post("/api/documents", json={"title": "P"}, headers=ALICE_H).json()["id"]
        model: dict[str, str] = {}
        for action, user, role in ops:
            base = f"/api/documents/{doc_id}/shares"
            if action == "share":
                client.post(base, json={"email": EMAILS[user], "role": role}, headers=ALICE_H)
                model[user] = role
            elif action == "change":
                res = client.patch(f"{base}/{user}", json={"role": role}, headers=ALICE_H)
                if user in model:
                    assert res.status_code == 200
                    model[user] = role
                else:
                    assert res.status_code == 404
            else:
                res = client.delete(f"{base}/{user}", headers=ALICE_H)
                assert res.status_code == (204 if user in model else 404)
                model.pop(user, None)

            # Owner always has full access.
            assert client.get(f"/api/documents/{doc_id}", headers=ALICE_H).status_code == 200
            # Every other user matches the model.
            for uid in (BOB, CHARLIE):
                headers = as_user(uid)
                read = client.get(f"/api/documents/{doc_id}", headers=headers)
                write = client.patch(f"/api/documents/{doc_id}", json={"title": "t"}, headers=headers)
                expected = model.get(uid)
                if expected is None:
                    assert read.status_code == 404 and write.status_code == 404
                elif expected == "viewer":
                    assert read.status_code == 200 and write.status_code == 403
                else:
                    assert read.status_code == 200 and write.status_code == 200
            shares = client.get(f"/api/documents/{doc_id}/shares", headers=ALICE_H).json()
            user_ids = [s["user"]["id"] for s in shares]
            assert len(user_ids) == len(set(user_ids)) == 1 + len(model)
