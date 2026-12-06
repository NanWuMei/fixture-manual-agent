"""入库管线：md 入库、五库路由、元数据字段、扫描版 PDF 提示。"""
import pytest

from app.models import Chunk, Document
from app.services.ingest.parse import ScannedPdfError, parse_pdf
from app.services.ingest.service import ingest_document, route_collection
from app.services.rag.store import COLLECTIONS, reset_store

MD = """# 课程设计说明书范例

## 第一章 零件分析
拨叉831003零件，材料HT200，Φ22H12花键底孔。

## 第二章 夹具设计
采用一面两销定位方案，螺旋夹紧机构。

最后更新日期：2016-01-01
"""


def test_route_collections():
    assert route_collection("范文") == COLLECTIONS["范文"]
    assert route_collection("标准件") == COLLECTIONS["标准件"]
    assert route_collection(None) == COLLECTIONS["范文"]
    assert route_collection("不存在") == COLLECTIONS["范文"]


def test_ingest_md(db_session, tmp_path):
    f = tmp_path / "范例.md"
    f.write_text(MD, encoding="utf-8")
    doc = ingest_document(
        db_session,
        file_path=str(f),
        filename="范例.md",
        file_type="md",
        content_category="范文",
    )
    assert doc.status == "parsed"
    chunks = db_session.query(Chunk).filter(Chunk.document_id == doc.id).all()
    assert len(chunks) > 0
    meta = chunks[0].metadata_json
    # PRD 15 字段子集
    for key in ("chunk_id", "source", "chunk_type", "content_category", "last_updated", "owner"):
        assert key in meta, key
    assert all(c.collection == "exemplars" for c in chunks)
    # 更新日期已入元数据且移出正文
    assert meta["last_updated"] == "2016-01-01"
    assert all("最后更新日期" not in c.content for c in chunks)


def test_scanned_pdf_rejected(db_session, tmp_path, monkeypatch):
    f = tmp_path / "扫描版.pdf"
    f.write_bytes(b"%PDF-1.4 fake")

    class FakePage:
        def extract_text(self):
            return ""

    class FakeReader:
        def __init__(self, path):
            self.pages = [FakePage(), FakePage()]

    monkeypatch.setattr("app.services.ingest.parse.PdfReader", FakeReader)
    with pytest.raises(ScannedPdfError) as exc_info:
        ingest_document(
            db_session, file_path=str(f), filename="扫描版.pdf", file_type="pdf"
        )
    assert "暂不支持扫描版" in str(exc_info.value)
    doc = db_session.query(Document).filter(Document.filename == "扫描版.pdf").one()
    assert doc.status == "failed"


def test_pdf_parse_success(tmp_path, monkeypatch):
    class FakePage:
        def extract_text(self):
            return "拨叉 831003 工序卡"

    class FakeReader:
        def __init__(self, path):
            self.pages = [FakePage()]

    monkeypatch.setattr("app.services.ingest.parse.PdfReader", FakeReader)
    f = tmp_path / "文字版.pdf"
    f.write_bytes(b"%PDF-1.4")
    parsed = parse_pdf(str(f))
    assert parsed.pages[0].page == 1
    assert "831003" in parsed.text
