"""导出：标题层级、溯源标记解析、文件可打开。"""
from docx import Document as DocxDocument

from app.models import Chapter, Manual
from app.services.export.docx_export import build_docx


def _manual(db_session):
    m = Manual(title="拨叉夹具说明书", demand_text="x", doc_config={"domain": "机械制造"})
    db_session.add(m)
    db_session.flush()
    db_session.add(
        Chapter(
            manual_id=m.id,
            index=1,
            title="零件分析",
            content="一、零件功用\n拨叉831003用于变速机构。〔来源M1〕\n二、技术要求\nΦ22H12花键底孔。",
            source_refs=[{"chunk_pk": 1, "source": "范例.pdf", "page": 3, "excerpt": "拨叉831003"}],
        )
    )
    db_session.commit()
    return m


def test_docx_build_and_reopen(db_session):
    m = _manual(db_session)
    data = build_docx(m)
    assert data[:2] == b"PK"  # zip 容器
    doc = DocxDocument(__import__("io").BytesIO(data))
    headings = [p.text for p in doc.paragraphs if p.style.name.startswith("Heading")]
    assert any("零件分析" in h for h in headings)
    text = "\n".join(p.text for p in doc.paragraphs)
    assert "拨叉831003" in text
    # 来源标记不外泄到正文（应进批注或行内标注）
    assert "〔来源M1〕" not in text
    # 溯源信息至少以一种形式存在：Word 批注 或 行内标注
    part_names = [str(p.partname) for p in doc.part.package.parts]
    assert any("comments" in n for n in part_names) or "范例.pdf" in text
