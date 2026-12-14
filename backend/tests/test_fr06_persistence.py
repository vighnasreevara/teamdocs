"""FR-06 Persistence: data survives restarts; timestamps move; concurrent edits never silently overwrite."""

from datetime import datetime

from fastapi.testclient import TestClient

from app.main import create_app
from tests.conftest import ALICE_H, BOB_H, RICH_DOC, create_doc, make_settings, share


def test_documents_and_shares_survive_app_restart(db_path):
    with TestClient(create_app(make_settings(db_path))) as c1:
        doc = create_doc(c1)
        c1.patch(f"/api/documents/{doc['id']}", json={"content": RICH_DOC, "version": 1}, headers=ALICE_H)
        share(c1, doc["id"])
    # A brand-new app instance (new engine, new sessions) on the same database.
    with TestClient(create_app(make_settings(db_path))) as c2:
        got = c2.get(f"/api/documents/{doc['id']}", headers=BOB_H)
        assert got.status_code == 200
        assert got.json()["content"] == RICH_DOC
        assert got.json()["role"] == "editor"


def test_timestamps_recorded_and_updated(client):
    doc = create_doc(client)
    created = datetime.fromisoformat(doc["created_at"])
    res = client.patch(f"/api/documents/{doc['id']}", json={"content": RICH_DOC, "version": 1}, headers=ALICE_H)
    updated = datetime.fromisoformat(res.json()["updated_at"])
    assert updated >= created
    assert res.json()["created_at"] == doc["created_at"]


def test_stale_save_is_rejected_with_409(client):
    """Alice and Bob both load v1; Bob saves first; Alice's stale save must not overwrite Bob."""
    doc = create_doc(client)
    share(client, doc["id"])
    bob_content = {"type": "doc", "content": [{"type": "paragraph", "content": [{"type": "text", "text": "Bob"}]}]}
    alice_content = {"type": "doc", "content": [{"type": "paragraph", "content": [{"type": "text", "text": "Al"}]}]}
    assert client.patch(f"/api/documents/{doc['id']}", json={"content": bob_content, "version": 1},
                        headers=BOB_H).status_code == 200
    res = client.patch(f"/api/documents/{doc['id']}", json={"content": alice_content, "version": 1},
                       headers=ALICE_H)
    assert res.status_code == 409
    assert res.json()["current_version"] == 2
    assert "Reload" in res.json()["detail"]
    assert client.get(f"/api/documents/{doc['id']}", headers=ALICE_H).json()["content"] == bob_content


def test_versions_increase_monotonically(client):
    doc = create_doc(client)
    version = 1
    for _ in range(3):
        res = client.patch(f"/api/documents/{doc['id']}", json={"content": RICH_DOC, "version": version},
                           headers=ALICE_H)
        assert res.json()["version"] == version + 1
        version += 1


def test_postgres_engine_is_pooler_safe_and_locks_down_tables():
    """Supabase: no prepared statements (pooler-safe) and RLS turned on for our tables."""
    from unittest.mock import MagicMock

    from app.db import Base, lock_down_public_tables, make_engine

    engine = make_engine("postgresql+psycopg://u:p@localhost:5432/db")
    assert engine.dialect.name == "postgresql"
    assert engine.pool.size() == 5

    fake = MagicMock()
    fake.dialect.name = "postgresql"
    lock_down_public_tables(fake)
    sql = [c.args[0] for c in fake.begin().__enter__().exec_driver_sql.call_args_list]
    assert sql == [f'ALTER TABLE "{t.name}" ENABLE ROW LEVEL SECURITY' for t in Base.metadata.sorted_tables]

    sqlite = MagicMock()
    sqlite.dialect.name = "sqlite"
    lock_down_public_tables(sqlite)
    sqlite.begin.assert_not_called()
