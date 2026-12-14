"""NFR Observability: health, request IDs, structured logs without content, Prometheus metrics."""

import json

from tests.conftest import ALICE_H, CHARLIE_H, RICH_DOC, create_doc


def test_health_reports_database(client):
    assert client.get("/api/health").json() == {"status": "ok", "database": "ok"}


def test_request_id_generated_and_echoed(client):
    generated = client.get("/api/health").headers["X-Request-ID"]
    assert len(generated) >= 8
    echoed = client.get("/api/health", headers={"X-Request-ID": "trace-abc-123"}).headers["X-Request-ID"]
    assert echoed == "trace-abc-123"


def test_logs_are_json_with_request_id_and_no_document_text(client, capsys):
    capsys.readouterr()
    doc = create_doc(client)
    secret = {"type": "doc", "content": [{"type": "paragraph",
                                          "content": [{"type": "text", "text": "TOP-SECRET-PLAN"}]}]}
    client.patch(f"/api/documents/{doc['id']}", json={"content": secret, "version": 1},
                 headers={**ALICE_H, "X-Request-ID": "req-42"})
    out = capsys.readouterr().out
    lines = [json.loads(line) for line in out.splitlines() if line.startswith("{")]
    assert lines, "expected JSON log lines"
    save_lines = [entry for entry in lines if entry.get("request_id") == "req-42"]
    assert any(entry["msg"] == "document updated" for entry in save_lines)
    access = [entry for entry in save_lines if entry["logger"] == "teamdocs.access"]
    assert access and access[0]["status"] == 200 and "duration_ms" in access[0]
    assert "TOP-SECRET-PLAN" not in out


def test_metrics_endpoint_exposes_domain_counters(client):
    doc = create_doc(client)
    client.patch(f"/api/documents/{doc['id']}", json={"content": RICH_DOC, "version": 1}, headers=ALICE_H)
    client.patch(f"/api/documents/{doc['id']}", json={"content": RICH_DOC, "version": 1}, headers=ALICE_H)
    client.get(f"/api/documents/{doc['id']}", headers=CHARLIE_H)
    body = client.get("/metrics").text
    for name in ("teamdocs_http_requests_total", "teamdocs_http_request_duration_seconds",
                 "teamdocs_documents_created_total", 'teamdocs_document_saves_total{outcome="conflict"}',
                 'teamdocs_authz_denied_total{permission="read",reason="no_access"}'):
        assert name in body, name
    # Routes are labelled by template, not raw path, so IDs do not explode cardinality.
    assert doc["id"] not in body
    assert 'route="/api/documents/{doc_id}"' in body


def test_client_errors_are_accepted_and_logged(client, capsys):
    capsys.readouterr()
    res = client.post("/api/telemetry/client-errors", json={"message": "TypeError: x is undefined",
                                                             "url": "/docs/1"})
    assert res.status_code == 202
    assert "client error" in capsys.readouterr().out


def test_errors_share_one_shape(client):
    for res in (client.get("/api/documents"),  # 401
                client.get("/api/documents/nope", headers=ALICE_H),  # 404
                client.post("/api/documents", json={"title": ""}, headers=ALICE_H)):  # 422
        assert isinstance(res.json()["detail"], str)


def test_metrics_can_require_a_token(db_path):
    from dataclasses import replace

    from fastapi.testclient import TestClient

    from app.main import create_app
    from tests.conftest import make_settings

    settings = replace(make_settings(db_path), metrics_token="s3cret")
    with TestClient(create_app(settings)) as c:
        assert c.get("/metrics").status_code == 401
        assert c.get("/metrics", headers={"Authorization": "Bearer wrong"}).status_code == 401
        ok = c.get("/metrics", headers={"Authorization": "Bearer s3cret"})
        assert ok.status_code == 200 and "teamdocs_http_requests_total" in ok.text
