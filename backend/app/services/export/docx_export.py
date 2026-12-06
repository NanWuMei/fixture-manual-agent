""".docx 导出：标题层级 + 溯源批注（优先 Word 批注，不支持则行内标注）。"""
import io
import re

from docx import Document
from docx.shared import Pt

from app.models import Chapter, Manual

_SUB_HEADING = re.compile(r"^(第[一二三四五六七八九十]+节|[一二三四五六七八九十]+、|（[一二三四五六七八九十]+）|\d+(?:\.\d+){0,2}\s+)")
_CHAPTER_PREFIX = re.compile(r"^第\s*\d+\s*章[：:　\s]*")
_SOURCE_MARK = re.compile(r"〔来源(M\d+)〕")

AUTHOR = "AI-Agent"


def _resolve_ref(refs: list, mark: str) -> dict | None:
    try:
        idx = int(mark[1:]) - 1  # M1 → 0
    except ValueError:
        return None
    if 0 <= idx < len(refs):
        return refs[idx]
    return None


def _try_add_comment(document, run, text: str) -> bool:
    """python-docx >= 1.2.0：document.add_comment(runs, text, author, initials)。"""
    fn = getattr(document, "add_comment", None)
    if fn is None:
        return False
    try:
        fn([run], text, author=AUTHOR, initials="AI")
        return True
    except TypeError:
        try:
            fn([run], text)
            return True
        except Exception:
            return False
    except Exception:
        return False


def _add_paragraph(document, chapter: Chapter, text: str, style: str | None = None):
    para = document.add_paragraph(style=style)
    refs = chapter.source_refs or []
    pos = 0
    pending_comment_parts: list[str] = []
    for m in _SOURCE_MARK.finditer(text):
        if m.start() > pos:
            para.add_run(text[pos : m.start()])
        ref = _resolve_ref(refs, m.group(1))
        if ref:
            pending_comment_parts.append(
                f"来源：{ref.get('source', '?')}"
                + (f"，第 {ref.get('page')} 页" if ref.get("page") else "")
                + f"\n原文：{ref.get('excerpt', '')}"
            )
        pos = m.end()
    if pos < len(text):
        para.add_run(text[pos:])
    if pending_comment_parts:
        comment_text = "\n---\n".join(pending_comment_parts)
        anchor = para.runs[-1] if para.runs else para.add_run("")
        if not _try_add_comment(document, anchor, comment_text):
            para.add_run("【" + "；".join(p.splitlines()[0] for p in pending_comment_parts) + "】").font.size = Pt(9)


def build_docx(manual: Manual) -> bytes:
    document = Document()
    core = document.core_properties
    core.title = manual.title or "专用夹具设计说明书"
    core.author = AUTHOR

    document.add_heading(manual.title or "专用夹具设计说明书", level=0)

    info = document.add_paragraph()
    cfg = manual.doc_config or {}
    info.add_run(
        f"领域：{cfg.get('domain', '-')}　类型：{cfg.get('doc_type', '-')}　"
        f"风格：{cfg.get('style', '-')}　目标字数：{cfg.get('target_words', '-')}"
    ).font.size = Pt(9)

    chapters: list[Chapter] = sorted(manual.chapters, key=lambda c: c.index)
    for chapter in chapters:
        if not chapter.content:
            continue
        clean_title = _CHAPTER_PREFIX.sub("", chapter.title).strip() or chapter.title
        document.add_heading(f"第{chapter.index}章　{clean_title}", level=1)
        for block in chapter.content.split("\n"):
            block = block.strip()
            if not block:
                continue
            if _SUB_HEADING.match(block) and len(block) <= 60:
                document.add_heading(block, level=2)
            else:
                _add_paragraph(document, chapter, block)

    buf = io.BytesIO()
    document.save(buf)
    return buf.getvalue()
