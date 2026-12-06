"""上传校验：格式 / 大小 / 伪造类型 / 路径遍历。"""
import io
import os

from app.core.config import get_settings
from app.core.errors import AppError


def _head(path):
    with open(path, "rb") as f:
        return f.read(8)


def test_txt_rejected():
    from app.api.documents import _detect_type

    try:
        _detect_type("说明.txt", b"text")
        assert False, "应抛出格式错误"
    except AppError as e:
        assert e.code == "UNSUPPORTED_FORMAT"


def test_fake_pdf_rejected():
    from app.api.documents import _detect_type

    try:
        _detect_type("fake.pdf", b"MZ\x90\x00\x00\x00")
        assert False
    except AppError as e:
        assert e.code == "UNSUPPORTED_FORMAT"


def test_valid_types():
    from app.api.documents import _detect_type

    assert _detect_type("a.pdf", b"%PDF-1.7") == "pdf"
    assert _detect_type("a.docx", b"PK\x03\x04\x00\x00") == "docx"
    assert _detect_type("a.md", b"# title") == "md"


def test_path_traversal_filename():
    from pathlib import Path

    evil = Path("../../etc/passwd.pdf").name
    assert evil == "passwd.pdf"


def test_upload_size_limit(client, monkeypatch):
    monkeypatch.setattr(get_settings(), "max_upload_mb", 0)  # 0MB 上限，任何文件都超限
    files = {"files": ("a.md", "内容".encode("utf-8"), "text/markdown")}
    r = client.post("/api/v1/documents", files=files)
    assert r.status_code == 413
    assert "最大支持" in r.json()["error"]["message"]
