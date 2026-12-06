"""全局优化 Agent：逐章修复审计问题 + 术语/风格/衔接统一。"""
from sqlalchemy.orm import Session

from app.core.errors import AppError, ErrorCode
from app.models import Chapter, Manual
from app.schemas import OptimizeOutput
from app.services.agents.parser import ParseError, parse_optimize
from app.services.context import GlobalContext, render_prompt
from app.services.llm import get_llm

MAX_PARSE_RETRIES = 1


async def optimize_chapter(session: Session, manual: Manual, chapter: Chapter) -> OptimizeOutput:
    ctx = GlobalContext(manual)
    vars = ctx.prompt_vars(chapter.index)
    vars["chapter_content"] = chapter.content
    report = chapter.audit_report or {}
    details = report.get("audit_details") or []
    if details:
        audit_text = "\n".join(
            f"{i+1}. [{d.get('severity')}] {d.get('type')}：{d.get('error_segment')} → 建议：{d.get('fix_suggestion')}"
            for i, d in enumerate(details)
        )
    else:
        audit_text = "（无审计问题，执行常规润色）"
    vars["audit_report"] = audit_text
    prompt = render_prompt("optimize.md", **vars)

    llm = get_llm()
    last_err: Exception | None = None
    for attempt in range(MAX_PARSE_RETRIES + 1):
        try:
            resp = await llm.chat(
                [{"role": "user", "content": prompt}],
                purpose="optimize",
                manual_id=manual.id,
                session=session,
                temperature=0.3,
            )
            output = parse_optimize(resp.content)
            chapter.content = output.content
            session.commit()
            return output
        except ParseError as exc:
            last_err = exc
            if attempt < MAX_PARSE_RETRIES:
                prompt += "\n\n# Reminder\n上一次输出未使用规定的 @@@ 分隔符，请严格按格式重新输出。"
                continue
    raise AppError(ErrorCode.PARSE_ERROR, f"第{chapter.index}章优化解析失败：{last_err}", 502)
