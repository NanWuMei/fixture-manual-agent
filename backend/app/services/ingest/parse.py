from dataclasses import dataclass, field

from pypdf import PdfReader


class ScannedPdfError(Exception):
    """扫描版 PDF（无可复制文字）"""


@dataclass
class ParsedPage:
    page: int  # 从 1 开始
    text: str


@dataclass
class ParsedDocument:
    text: str
    pages: list[ParsedPage] = field(default_factory=list)
    tables: list[str] = field(default_factory=list)  # 结构化后的表格文本


def parse_markdown(text: str) -> ParsedDocument:
    return ParsedDocument(text=text)


def parse_pdf(path: str) -> ParsedDocument:
    reader = PdfReader(path)
    pages: list[ParsedPage] = []
    for i, page in enumerate(reader.pages, start=1):
        try:
            t = page.extract_text() or ""
        except Exception:
            t = ""
        if t.strip():
            pages.append(ParsedPage(page=i, text=t))
    if not pages:
        raise ScannedPdfError("暂不支持扫描版 PDF，请使用 Markdown 或文字版 PDF")
    return ParsedDocument(text="\n\n".join(p.text for p in pages), pages=pages)


def parse_docx(path: str) -> ParsedDocument:
    from docx import Document

    doc = Document(path)
    parts = [p.text for p in doc.paragraphs if p.text.strip()]
    for table in doc.tables:
        rows = ["\t".join(cell.text.strip() for cell in row.cells) for row in table.rows]
        parts.append("\n".join(rows))
    text = "\n".join(parts)
    return ParsedDocument(text=text, pages=[ParsedPage(page=1, text=text)] if text.strip() else [])


def parse_by_type(path: str, file_type: str) -> ParsedDocument:
    if file_type == "pdf":
        return parse_pdf(path)
    if file_type == "docx":
        return parse_docx(path)
    if file_type == "md":
        with open(path, encoding="utf-8", errors="replace") as f:
            return parse_markdown(f.read())
    raise ValueError(f"不支持的文件类型：{file_type}")
