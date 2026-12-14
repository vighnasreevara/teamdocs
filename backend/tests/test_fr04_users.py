"""FR-04 Users: three seeded demo users; every document endpoint requires one."""

from app.seed import ALICE
from tests.conftest import ALICE_H


def test_three_demo_users_seeded(client):
    users = client.get("/api/users").json()
    assert sorted(u["email"] for u in users) == [
        "alice@teamdocs.dev", "bob@teamdocs.dev", "charlie@teamdocs.dev"]
    assert all(u["color"].startswith("#") for u in users)


def test_seeding_is_idempotent_across_restarts(db_path):
    from fastapi.testclient import TestClient

    from app.main import create_app
    from tests.conftest import make_settings

    for _ in range(2):
        with TestClient(create_app(make_settings(db_path))) as c:
            assert len(c.get("/api/users").json()) == 3


def test_me_returns_current_user(client):
    assert client.get("/api/me", headers=ALICE_H).json()["id"] == ALICE


def test_missing_user_header_is_401(client):
    for method, path in [("get", "/api/documents"), ("post", "/api/documents"), ("get", "/api/me")]:
        res = getattr(client, method)(path)
        assert res.status_code == 401, path
        assert "Sign in" in res.json()["detail"]


def test_unknown_user_is_401(client):
    assert client.get("/api/documents", headers={"X-User-Id": "nobody"}).status_code == 401
