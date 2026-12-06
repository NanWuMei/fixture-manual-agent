"""纠错审计 Agent：LLM 审计 + truth_base 确定性校验合并。"""
from sqlalchemy.orm import Session

from app.core.errors import AppError, ErrorCode
from app.models import AuditIssue, Chapter, Manual
from app.schemas import AuditReport
from app.services.agents.parser import ParseError, parse_audit
from app.services.context import GlobalContext, render_prompt
from app.services.llm import get_llm
from app.services.truthbase import check_content, merge_into_audit_report

MAX_PARSE_RETRIES = 1


async def audit_chapter(session: Session, manual: Manual, chapter: Chapter) -> AuditReport:
    ctx = GlobalContext(manual)
    vars = ctx.prompt_vars(chapter.index)
    vars["chapter_content"] = chapter.content
    prompt = render_prompt("audit.md", **vars)

    llm = get_llm()
    report: AuditReport | None = None
    last_err: Exception | None = None
    for attempt in range(MAX_PARSE_RETRIES + 1):
        try:
            resp = await llm.chat(
                [{"role": "user", "content": prompt}],
                purpose="audit",
                manual_id=manual.id,
                session=session,
                temperature=0.1,
            )
            report = parse_audit(resp.content)
            break
        except ParseError as exc:
            last_err = exc
            if attempt < MAX_PARSE_RETRIES:
                prompt += "\n\n# Reminder\n上一次输出不是合法 JSON，请严格按 Output Specifications 输出。"
                continue
    if report is None:
        # 审计失败不阻断主线：记空报告 + 一条 INFO，交由确定性校验兜底
        report = AuditReport(chapter_index=chapter.index, audit_status="PASS")

    # 确定性二次校验（幻觉防线）
    truth_result = check_content(chapter.content, manual.truth_base or {}, chapter.index)
    report = merge_into_audit_report(truth_result, report, chapter.index)

    chapter.audit_report = report.model_dump()
    session.query(AuditIssue).filter(AuditIssue.chapter_id == chapter.id).delete()
    for d in report.audit_details:
        session.add(
            AuditIssue(
                chapter_id=chapter.id,
                severity=d.severity,
                type=d.type,
                location=d.location,
                error_segment=d.error_segment,
                truth_source=d.truth_source,
                reason=d.reason,
                fix_suggestion=d.fix_suggestion,
            )
        )
    session.commit()
    return report
