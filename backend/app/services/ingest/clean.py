"""四层清洗（纯函数，可单测）。OCR 层暂缓（PRD 已确认）。"""
import re

_MD_SYMBOLS = re.compile(r"(?m)^#{1,6}\s+|^\s*[-*_]{3,}\s*$")
_BOLD_ITALIC = re.compile(r"\*\*?|__?")
_LAST_UPDATED = re.compile(r"最后更新日期[:：]\s*([0-9]{4}[-/年][0-9]{1,2}[-/月][0-9]{1,2}日?)")
_PAGE_NO = re.compile(r"^\s*[-—]?\s*\d{1,4}\s*[-—]?\s*$")
# 常见水印词
_WATERMARKS = ("内部资料", "仅限学习使用", "扫描版", "WATERMARK")


def clean_markdown_symbols(text: str) -> str:
    """第一层 a：移除 Markdown 标题、分隔线、加粗斜体标记。"""
    text = _MD_SYMBOLS.sub("", text)
    text = _BOLD_ITALIC.sub("", text)
    return text


def remove_headers_footers(page_texts: list[str]) -> list[str]:
    """第一层 b：移除跨页重复的页眉页脚与孤立页码行。"""
    if not page_texts:
        return page_texts
    # 统计每个首行/尾行出现的页数
    from collections import Counter

    first = Counter()
    last = Counter()
    lines_per_page = []
    for pt in page_texts:
        lines = [l for l in pt.splitlines() if l.strip()]
        lines_per_page.append(lines)
        if lines:
            first[lines[0].strip()] += 1
            last[lines[-1].strip()] += 1
    repeated = {t for t, c in first.items() if c >= max(2, len(page_texts) // 2)}
    repeated |= {t for t, c in last.items() if c >= max(2, len(page_texts) // 2)}

    out = []
    for lines in lines_per_page:
        kept = []
        for i, line in enumerate(lines):
            s = line.strip()
            if s in _WATERMARKS or s in repeated:
                continue
            if _PAGE_NO.match(s):
                continue
            kept.append(line)
        out.append("\n".join(kept))
    return out


def normalize_punct(text: str) -> str:
    """第一层 c：统一全角/半角与常见编码错误。"""
    trans = str.maketrans({"，": ",", "。": ".", "：": ":", "；": ";", "（": "(", "）": ")"})
    # 中文正文保留全角逗号句号更自然：仅修正明显编码错误与混用空格
    text = text.replace("　", " ").replace("\xa0", " ")
    return text


def extract_last_updated(text: str) -> tuple[str, str | None]:
    """第一层 d：提取'最后更新日期'入元数据，从正文移除。"""
    m = _LAST_UPDATED.search(text)
    if not m:
        return text, None
    return (text[: m.start()] + text[m.end() :], m.group(1))


_MD_TABLE_ROW = re.compile(r"^\s*\|.*\|\s*$")


def structure_markdown_tables(text: str) -> tuple[str, list[str]]:
    """第三层：Markdown 表格结构化——拆出为独立表格块（表名+表头+数据行）。"""
    lines = text.splitlines()
    tables: list[str] = []
    body: list[str] = []
    i = 0
    while i < len(lines):
        if _MD_TABLE_ROW.match(lines[i]):
            block = []
            while i < len(lines) and _MD_TABLE_ROW.match(lines[i]):
                cells = [c.strip() for c in lines[i].strip().strip("|").split("|")]
                if not all(set(c) <= {"-", ":", " "} for c in cells):  # 跳过分隔行
                    block.append(cells)
                i += 1
            if block:
                header, rows = block[0], block[1:]
                tables.append(
                    "表头：" + " | ".join(header) + "\n" + "\n".join(" | ".join(r) for r in rows)
                )
            continue
        body.append(lines[i])
        i += 1
    return "\n".join(body), tables


def clean_document(page_texts: list[str]) -> tuple[list[str], list[str], str | None]:
    """执行清洗链，返回 (清洗后分页文本, 表格块列表, 最后更新日期)。"""
    pages = [normalize_punct(clean_markdown_symbols(t)) for t in page_texts]
    pages = remove_headers_footers(pages)
    joined, updated = extract_last_updated("\n\n".join(pages))
    body, tables = structure_markdown_tables(joined)
    return [body], tables, updated
