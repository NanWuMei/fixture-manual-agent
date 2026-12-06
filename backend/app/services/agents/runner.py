"""说明书生成编排：逐章 生成→审计，SSE 推进度，断点可续跑。"""
import time
from collections.abc import Awaitable, Callable

from sqlalchemy.orm import Session

from app.core.db import SessionLocal
from app.core.errors import AppError, ErrorCode
from app.core.logging import logger
from app.models import Chapter, Manual

EmitFn = Callable[[dict], Awaitable[None]]


async def _emit(emit: EmitFn | None, event: dict) -> None:
    if emit is not None:
        await emit(event)


def _get_manual(session: Session, manual_id: int) -> Manual:
    manual = session.get(Manual, manual_id)
    if manual is None:
        raise AppError(ErrorCode.NOT_FOUND, "说明书不存在", 404)
    return manual


def _count_terminology_unified(revision_log: str, terminology: list) -> int:
    """统计修订日志中实际统一到的标准术语数（弹窗"共统一术语X处"）。"""
    if not revision_log:
        return 0
    return sum(1 for term in terminology if term and term in revision_log)


async def run_generate(manual_id: int, emit: EmitFn | None = None) -> None:
    """逐章生成 + 审计。已 done 的章节跳过（中断恢复）。"""
    with SessionLocal() as session:
        manual = _get_manual(session, manual_id)
        if not manual.outline:
            raise AppError(ErrorCode.INVALID_STATE, "尚未生成大纲，无法生成全文", 409)
        manual.status = "generating"
        manual.error_msg = None
        session.commit()
        started = time.monotonic()

    try:
        from app.services.agents.audit_agent import audit_chapter
        from app.services.agents.chapter_agent import generate_chapter

        with SessionLocal() as session:
            chapters = (
                session.query(Chapter)
                .filter(Chapter.manual_id == manual_id)
                .order_by(Chapter.index)
                .all()
            )
            for chapter in chapters:
                if chapter.status == "done":
                    continue  # 断点续跑：不重复生成
                try:
                    chapter.status = "generating"
                    session.commit()
                    await _emit(
                        emit,
                        {
                            "type": "progress",
                            "chapter_index": chapter.index,
                            "chapter_title": chapter.title,
                            "stage": "generating",
                        },
                    )
                    manual = _get_manual(session, manual_id)
                    await generate_chapter(session, manual, chapter)

                    chapter.status = "auditing"
                    session.commit()
                    await _emit(
                        emit,
                        {
                            "type": "progress",
                            "chapter_index": chapter.index,
                            "chapter_title": chapter.title,
                            "stage": "auditing",
                        },
                    )
                    manual = _get_manual(session, manual_id)
                    report = await audit_chapter(session, manual, chapter)
                    chapter.status = "done"
                    session.commit()
                    await _emit(
                        emit,
                        {
                            "type": "progress",
                            "chapter_index": chapter.index,
                            "chapter_title": chapter.title,
                            "stage": "done",
                            "audit_status": report.audit_status,
                            "critical_count": report.critical_count,
                        },
                    )
                except Exception as exc:
                    logger.exception("第%d章生成失败", chapter.index)
                    chapter.status = "failed"
                    chapter.error_msg = f"{type(exc).__name__}: {exc}"[:500]
                    session.commit()
                    raise

        with SessionLocal() as session:
            manual = _get_manual(session, manual_id)
            manual.status = "completed"
            session.commit()
        await _emit(
            emit,
            {
                "type": "done",
                "manual_id": manual_id,
                "total_ms": int((time.monotonic() - started) * 1000),
            },
        )
    except AppError as exc:
        with SessionLocal() as session:
            manual = _get_manual(session, manual_id)
            manual.status = "failed"
            manual.error_msg = exc.message
            session.commit()
        await _emit(
            emit,
            {"type": "error", "error": {"code": exc.code.value, "message": exc.message}},
        )
        raise
    except Exception as exc:
        with SessionLocal() as session:
            manual = _get_manual(session, manual_id)
            manual.status = "failed"
            manual.error_msg = f"{type(exc).__name__}: {exc}"[:500]
            session.commit()
        await _emit(
            emit,
            {
                "type": "error",
                "error": {"code": "INTERNAL_ERROR", "message": f"生成失败：{type(exc).__name__}"},
            },
        )
        raise


async def run_optimize(manual_id: int, emit: EmitFn | None = None) -> None:
    """全文全局优化：逐章调用优化 Agent。"""
    with SessionLocal() as session:
        manual = _get_manual(session, manual_id)
        if manual.status != "completed":
            raise AppError(ErrorCode.INVALID_STATE, "仅生成完成的说明书可执行全局优化", 409)
        manual.status = "optimizing"
        session.commit()
        started = time.monotonic()

    try:
        from app.services.agents.optimize_agent import optimize_chapter

        stats = {"terminology_unified": 0, "format_fixed": 0}
        with SessionLocal() as session:
            chapters = (
                session.query(Chapter)
                .filter(Chapter.manual_id == manual_id)
                .order_by(Chapter.index)
                .all()
            )
            for chapter in chapters:
                chapter.status = "optimizing"
                session.commit()
                await _emit(
                    emit,
                    {
                        "type": "progress",
                        "chapter_index": chapter.index,
                        "chapter_title": chapter.title,
                        "stage": "optimizing",
                    },
                )
                manual = _get_manual(session, manual_id)
                output = await optimize_chapter(session, manual, chapter)
                stats["terminology_unified"] += _count_terminology_unified(
                    output.revision_log, manual.terminology or []
                )
                audit = chapter.audit_report or {}
                stats["format_fixed"] += int(audit.get("critical_count", 0) or 0) + int(
                    audit.get("warning_count", 0) or 0
                )
                chapter.status = "done"
                session.commit()

        with SessionLocal() as session:
            manual = _get_manual(session, manual_id)
            manual.status = "completed"
            session.commit()
        await _emit(
            emit,
            {
                "type": "done",
                "manual_id": manual_id,
                "total_ms": int((time.monotonic() - started) * 1000),
                "terminology_unified": stats["terminology_unified"],
                "format_fixed": stats["format_fixed"],
            },
        )
    except Exception as exc:
        with SessionLocal() as session:
            manual = _get_manual(session, manual_id)
            manual.status = "failed"
            manual.error_msg = f"{type(exc).__name__}: {exc}"[:500]
            session.commit()
        await _emit(
            emit,
            {
                "type": "error",
                "error": {"code": "INTERNAL_ERROR", "message": f"优化失败：{type(exc).__name__}"},
            },
        )
        raise
