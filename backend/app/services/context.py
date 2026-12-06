"""全局上下文：doc_config / structure / truth_base / writing_memory / runtime_data。"""
from pathlib import Path

from jinja2 import Environment, StrictUndefined

from app.models import Chapter, Manual

PROMPT_DIR = Path(__file__).resolve().parent / "prompts"

_env = Environment(undefined=StrictUndefined, autoescape=False, trim_blocks=True, lstrip_blocks=True)


def render_prompt(template_name: str, **kwargs) -> str:
    tpl = _env.from_string((PROMPT_DIR / template_name).read_text(encoding="utf-8"))
    return tpl.render(**kwargs)


class GlobalContext:
    """从 Manual + Chapters 组装 PRD 全局上下文（只读视图）。"""

    def __init__(self, manual: Manual):
        self.manual = manual
        self.doc_config: dict = manual.doc_config or {}
        self.truth_base: dict = manual.truth_base or {}
        self.global_terminology: list[str] = manual.terminology or []
        chapters: list[Chapter] = sorted(manual.chapters, key=lambda c: c.index)
        self._chapters = chapters
        self.chapter_summaries: list[str] = [f"第{c.index}章摘要：{c.summary}" for c in chapters if c.summary]

    @property
    def total_chapters(self) -> int:
        return len(self.manual.outline or [])

    def outline_chapter(self, index: int) -> dict:
        """index 从 1 开始。"""
        outline = self.manual.outline or []
        if 1 <= index <= len(outline):
            return outline[index - 1]
        return {}

    def last_chunk_ending(self, upto_index: int) -> str:
        """上一章的衔接句/结尾，供本章开头承接。"""
        prev = [c for c in self._chapters if c.index < upto_index and c.bridge_sentence]
        return prev[-1].bridge_sentence if prev else ""

    def prompt_vars(self, chapter_index: int) -> dict:
        ch = self.outline_chapter(chapter_index)
        sections = ch.get("sections") or []
        section_lines = []
        for sec in sections:
            section_lines.append(sec.get("title", ""))
            for sub in sec.get("subsections") or []:
                section_lines.append("  " + sub)
        return {
            "doc_config": self.doc_config,
            "truth_base": _fmt(self.truth_base),
            "global_terminology": "、".join(self.global_terminology) or "（无）",
            "chapter_summaries": "\n".join(self.chapter_summaries) or "（本章为第一章）",
            "last_chunk_ending": self.last_chunk_ending(chapter_index) or "（无，本章为第一章）",
            "current_chapter_index": chapter_index,
            "total_chapters": self.total_chapters,
            "chapter_title": ch.get("title", ""),
            "chapter_key_points": "；".join(ch.get("key_points") or []),
            "chapter_suggested_words": ch.get("suggested_words", 0),
            "chapter_sections": "\n".join(section_lines) or "（本章无预设节/目结构）",
        }


def _fmt(d: dict) -> str:
    return "\n".join(f"{k}: {v}" for k, v in d.items()) if d else "（无）"
