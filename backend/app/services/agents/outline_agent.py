"""大纲生成 Agent：知识探测 → Prompt → LLM → 宽容解析（≤2 次重试）。"""
import re

from sqlalchemy.orm import Session

from app.core.errors import AppError, ErrorCode
from app.models import Chapter, Manual
from app.schemas import OutlineResult
from app.services.agents.industry_template import get_industry_template
from app.services.agents.parser import ParseError, parse_outline
from app.services.context import GlobalContext, render_prompt
from app.services.llm import get_llm
from app.services.rag.retrieve import scan_knowledge_coverage

MAX_PARSE_RETRIES = 2


def _keywords_from_demand(text: str) -> list[str]:
    """从需求文本抽取探测关键词：数字/字母/尺寸 token + 前导名词。"""
    tokens = re.findall(r"[Φφ∅]?\d+(?:\.\d+)?[A-Za-z0-9]*|\b[A-Za-z]{2,}\b|[\u4e00-\u9fa5]{2,6}", text)
    stop = {"说明书", "夹具", "设计", "专用", "工序", "的", "一个"}
    return [t for t in tokens if t not in stop][:8]


async def generate_outline(session: Session, manual: Manual) -> OutlineResult:
    ctx = GlobalContext(manual)
    keywords = _keywords_from_demand(manual.demand_text)
    coverage = scan_knowledge_coverage(session, keywords)
    scan_text = "\n".join(f"- {kw}: 命中 {n} 个相关分块" for kw, n in coverage.items()) or "（无命中）"
    template = get_industry_template(
        ctx.doc_config.get("domain", "机械制造"),
        ctx.doc_config.get("doc_type", "专用夹具设计说明书"),
    )
    vars = ctx.prompt_vars(1)
    vars.update(
        {
            "user_requirements": manual.demand_text or "（无额外要求）",
            "knowledge_scan": scan_text,
            "industry_template": template,
        }
    )
    prompt = render_prompt("outline.md", **vars)

    llm = get_llm()
    last_err: Exception | None = None
    for attempt in range(MAX_PARSE_RETRIES + 1):
        try:
            result = await llm.chat(
                [{"role": "user", "content": prompt}],
                purpose="outline",
                manual_id=manual.id,
                session=session,
                temperature=0.3,
            )
            outline = parse_outline(result.content)
            _persist_outline(session, manual, outline)
            return outline
        except ParseError as exc:
            last_err = exc
            if attempt < MAX_PARSE_RETRIES:
                prompt += "\n\n# Reminder\n上一次输出未通过格式校验，请严格按 Output Specifications 重新输出完整 JSON。"
                continue
    raise AppError(
        ErrorCode.PARSE_ERROR,
        f"大纲解析失败（重试 {MAX_PARSE_RETRIES} 次后仍失败）：{last_err}",
        http_status=502,
    )


def _persist_outline(session: Session, manual: Manual, outline: OutlineResult) -> None:
    def key_points_of(ch: dict) -> list[str]:
        # 检索/生成以目（三级标题）为要点；无三级结构时退回 key_points
        subs = [sub for s in ch.get("sections") or [] for sub in (s.get("subsections") or [])]
        return subs or (ch.get("key_points") or [])

    # 章节 id 重排为连续
    full = []
    for i, ch in enumerate(outline.full_outline, start=1):
        d = ch.model_dump()
        d["chapter_id"] = i
        full.append(d)
    manual.outline = full
    manual.terminology = outline.global_terminology
    # truth_base：以用户后续确认（PUT outline）为最终版，这里先存初值
    manual.truth_base = {**(manual.truth_base or {}), **outline.truth_base_init}
    manual.status = "outline_ready"
    # 重建章节占位（已有内容的不动）
    existing = {c.index: c for c in manual.chapters}
    for i, ch in enumerate(full, start=1):
        kp = key_points_of(ch)
        if i in existing:
            row = existing[i]
            row.title = ch["title"]
            row.suggested_words = ch["suggested_words"]
            row.key_points = kp
            continue
        session.add(
            Chapter(
                manual_id=manual.id,
                index=i,
                title=ch["title"],
                suggested_words=ch["suggested_words"],
                key_points=kp,
                status="pending",
            )
        )
    session.commit()
