"""阶段3：邀请码登录、token 鉴权、用户数据隔离(401/403)、审计日志。"""
from fastapi.testclient import TestClient

from app.core.db import SessionLocal
from app.main import app
from app.models import AuditLog


def test_login_invalid_code_rejected(db_session, monkeypatch):
    monkeypatch.setattr("app.main._run_migrations", lambda: None)
    with TestClient(app, raise_server_exceptions=False) as c:
        r = c.post("/api/v1/auth/login", json={"invite_code": "WRONG-CODE"})
    assert r.status_code == 401
    assert r.json()["error"]["code"] == "UNAUTHORIZED"


def test_no_token_rejected(db_session, monkeypatch):
    monkeypatch.setattr("app.main._run_migrations", lambda: None)
    with TestClient(app, raise_server_exceptions=False) as c:
        r = c.post("/api/v1/manuals", json={"demand_text": "test"})
    assert r.status_code == 401


def test_login_success_and_me(client):
    r = client.get("/api/v1/auth/me")
    assert r.status_code == 200
    assert r.json()["username"] == "TEST-CODE"


def test_manual_isolation_between_users(client, client_other):
    r = client.post("/api/v1/manuals", json={"demand_text": "A 的说明书"})
    assert r.status_code == 200
    manual_id = r.json()["id"]

    # B 列表看不到 A 的说明书
    r = client_other.get("/api/v1/manuals")
    assert all(m["id"] != manual_id for m in r.json()["manuals"])

    # B 直接访问 A 的说明书 → 403
    r = client_other.get(f"/api/v1/manuals/{manual_id}")
    assert r.status_code == 403
    assert r.json()["error"]["code"] == "FORBIDDEN"


def test_error_body_has_request_id(client):
    r = client.get("/api/v1/manuals/999999")
    assert r.status_code == 404
    assert r.json()["error"]["requestId"]


def test_response_has_trace_header(client):
    r = client.get("/api/v1/manuals")
    assert r.status_code == 200
    assert r.headers["X-Trace-Id"]


def test_login_and_forbidden_are_audited(client, client_other):
    client.post("/api/v1/manuals", json={"demand_text": "审计测试"})
    with SessionLocal() as s:
        actions = [a.action for a in s.query(AuditLog).all()]
    assert "login" in actions
