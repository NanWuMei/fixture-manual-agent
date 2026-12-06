"""第一层清洗：Markdown 符号 / 页眉页脚页码 / 更新日期 / 表格结构化。"""
from app.services.ingest.clean import (
    clean_markdown_symbols,
    extract_last_updated,
    normalize_punct,
    remove_headers_footers,
    structure_markdown_tables,
)


def test_remove_md_symbols():
    text = "# 第一章\n**加粗**内容\n---\n_斜体_\n正文"
    out = clean_markdown_symbols(text)
    assert "#" not in out and "**" not in out and "---" not in out
    assert "加粗内容" in out and "斜体" in out


def test_remove_headers_footers_repeated():
    pages = [f"机械设计手册\n第{i}页内容\n- {i} -" for i in range(1, 6)]
    out = remove_headers_footers(pages)
    assert all("机械设计手册" not in p for p in out)
    assert all(f"第{i}页内容" in p for i, p in enumerate(out, 1))


def test_keep_single_page_header():
    out = remove_headers_footers(["唯一标题\n正文内容"])
    assert "唯一标题" in out[0]  # 单页不当作页眉


def test_extract_last_updated():
    text, date = extract_last_updated("正文内容\n最后更新日期：2024-08-01\n更多正文")
    assert date == "2024-08-01"
    assert "最后更新日期" not in text


def test_structure_markdown_tables():
    text = "前文\n\n| 直径 | 余量 |\n| --- | --- |\n| 22 | 1.5 |\n\n后文"
    body, tables = structure_markdown_tables(text)
    assert len(tables) == 1
    assert "表头" in tables[0] and "22" in tables[0]
    assert "后文" in body and "|" not in body


def test_normalize_punct():
    assert "\xa0" not in normalize_punct("a b")
    assert normalize_punct("字　符") == "字 符"
