"""分块：chunk_size / overlap / 章节切分 / 元数据。"""
from app.services.ingest.chunk import chunk_markdown, chunk_plain


def test_plain_chunk_size_and_overlap():
    text = "字" * 1200
    items = chunk_plain(text, chunk_size=500, overlap=100)
    assert len(items) >= 3
    assert all(len(i.text) <= 500 for i in items)
    # 相邻块有重叠
    assert items[0].text[-100:] == items[1].text[:100]


def test_markdown_split_by_headings():
    text = "# 第一章 零件分析\n" + "甲" * 300 + "\n# 第二章 工艺设计\n" + "乙" * 300
    items = chunk_markdown(text, 500, 100)
    titles = {i.section_title for i in items}
    assert "第一章 零件分析" in titles
    assert "第二章 工艺设计" in titles
    assert all("甲" not in i.text or "第一章" in i.section_title for i in items)


def test_empty_input():
    assert chunk_plain("") == []


def test_short_text_single_chunk():
    items = chunk_plain("短文", 500, 100)
    assert len(items) == 1
