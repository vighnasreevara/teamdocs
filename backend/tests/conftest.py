from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from app.seed import ALICE, BOB, CHARLIE


def make_settings(db_path) -> Settings:
    return Settings(
        database_url=f"sqlite:///{db_path.as_posix()}",
        log_level="INFO",
        log_format="json",
        static_dir=db_path.parent / "no-frontend",
        cors_origins=(),
    )


@pytest.fixture
def db_path(tmp_path):
    return tmp_path / "test.db"


@pytest.fixture
def client(db_path):
    app = create_app(make_settings(db_path))
    with TestClient(app) as c:
        yield c


def as_user(user_id: str) -> dict:
    return {"X-User-Id": user_id}


ALICE_H, BOB_H, CHARLIE_H = as_user(ALICE), as_user(BOB), as_user(CHARLIE)

RICH_DOC = {
    "type": "doc",
    "content": [
        {"type": "heading", "attrs": {"level": 1}, "content": [{"type": "text", "text": "Q4 plan"}]},
        {"type": "paragraph", "content": [
            {"type": "text", "text": "Bold", "marks": [{"type": "bold"}]},
            {"type": "text", "text": " "},
            {"type": "text", "text": "italic", "marks": [{"type": "italic"}]},
            {"type": "text", "text": " "},
            {"type": "text", "text": "underline", "marks": [{"type": "underline"}]},
        ]},
        {"type": "heading", "attrs": {"level": 2}, "content": [{"type": "text", "text": "Goals"}]},
        {"type": "bulletList", "content": [
            {"type": "listItem", "content": [{"type": "paragraph", "content": [{"type": "text", "text": "Ship"}]}]},
            {"type": "listItem", "content": [{"type": "paragraph", "content": [{"type": "text", "text": "Grow"}]}]},
        ]},
        {"type": "orderedList", "attrs": {"start": 1}, "content": [
            {"type": "listItem", "content": [{"type": "paragraph", "content": [{"type": "text", "text": "One"}]}]},
        ]},
    ],
}


def create_doc(client, headers=ALICE_H, title="Q4 plan") -> dict:
    res = client.post("/api/documents", json={"title": title}, headers=headers)
    assert res.status_code == 201, res.text
    return res.json()


def share(client, doc_id, email="bob@teamdocs.dev", role="editor", headers=ALICE_H):
    return client.post(f"/api/documents/{doc_id}/shares", json={"email": email, "role": role}, headers=headers)
