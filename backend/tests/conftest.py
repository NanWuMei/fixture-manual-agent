"""测试环境：必须在导入 app 之前设置环境变量。"""
import os
import tempfile
from pathlib import Path

_TMP = tempfile.mkdtemp(prefix="fixture-test-")

os.environ["FIXTURE_ENV_FILE"] = str(Path(_TMP) / "nonexistent.env")

os.environ.update(
    {
        "DATABASE_URL": f"sqlite:///{_TMP}/test.db",
        "CHROMA_DIR": f"{_TMP}/chroma",
        "UPLOAD_DIR": f"{_TMP}/uploads",
        "EMBEDDING_PROVIDER": "hash",
        "EMBEDDING_MODEL": "hash",
        "LLM_API_KEY": "test-key",
        "LLM_BASE_URL": "https://test.invalid/v1",
        "LLM_MODEL": "test-model",
        "LLM_MAX_RETRIES": "0",
        "SEED_EXEMPLAR_MD": "",
        "INVITE_CODES": "TEST-CODE,OTHER-CODE",
    }
)

import pytest
from fastapi.testclient import TestClient

from app.core.db import Base, SessionLocal, engine
from app.main import app


@pytest.fixture()
def db_session():
    Base.metadata.create_all(engine)
    session = SessionLocal()
    yield session
    session.close()
    for table in reversed(Base.metadata.sorted_tables):
        session.execute(table.delete())
    session.commit()


@pytest.fixture()
def client(db_session, monkeypatch):
    # 单测已用 create_all 建表，跳过 lifespan 里的 alembic 迁移避免重复建表
    monkeypatch.setattr("app.main._run_migrations", lambda: None)
    with TestClient(app, raise_server_exceptions=False) as c:
        r = c.post("/api/v1/auth/login", json={"invite_code": "TEST-CODE"})
        assert r.status_code == 200, r.text
        c.headers["Authorization"] = f"Bearer {r.json()['token']}"
        yield c


@pytest.fixture()
def client_other(db_session, monkeypatch):
    """另一个用户（邀请码 OTHER-CODE），用于数据隔离/403 测试。"""
    monkeypatch.setattr("app.main._run_migrations", lambda: None)
    with TestClient(app, raise_server_exceptions=False) as c:
        r = c.post("/api/v1/auth/login", json={"invite_code": "OTHER-CODE"})
        assert r.status_code == 200, r.text
        c.headers["Authorization"] = f"Bearer {r.json()['token']}"
        yield c
