"""说明书：创建 / 大纲生成(SSE) / 大纲编辑回传 / 全文生成(SSE) / 优化(SSE) / 溯源 / 导出。"""
import asyncio
import time
import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, Query
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel, Field, ValidationError
from sqlalchemy.orm import Session

from app.api.deps import audit, get_current_user, get_manual_or_404, record_event, sse_frame
from app.core import storage
from app.core.db import get_db
from app.core.errors import AppError, ErrorCode
from app.core.logging import logger
from app.models import Chapter, Manual, User
from app.schemas import OutlineResult
from app.services.export.docx_export import build_docx
from app.services.rag.source_map import lookup_sources

router = APIRouter(prefix="/manuals", tags=["manuals"])

DEFAULT_DOC_CONFIG = {
    "title": "",
    "domain": "机械制造",
    "doc_type": "专用夹具设计说明书",
    "style": "专业、正式",
    "target_words": 12000,
    "current_word_count": 0,
}


class ManualCreate(BaseModel):
    demand_text: str = Field(min_length=1)
    title: str | None = None
    target_words: int | None = None
    document_ids: list[int] = Field(default_factory=list)


class OutlineUpdate(BaseModel):
    outline: list[dict]
    truth_base: dict = Field(default_factory=dict)
    terminology: list[str] = Field(default_factory=list)


class ChapterUpdate(BaseModel):
    content: str


def _manual_summary(m: Manual) -> dict:
    return {
        "id": m.id,
        "title": m.title,
        "status": m.status,
        "demand_text": m.demand_text,
        "error_msg": m.error_msg,
        "chapter_count": len(m.chapters),
        "created_at": m.created_at.isoformat() if m.created_at else None,
    }


@router.post("")
def create_manual(body: ManualCreate, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    cfg = dict(DEFAULT_DOC_CONFIG)
    if body.title:
        cfg["title"] = body.title
    if body.target_words:
        cfg["target_words"] = body.target_words
    cfg["document_ids"] = body.document_ids
    manual = Manual(
        title=cfg["title"] or body.demand_text[:30],
        demand_text=body.demand_text,
        doc_config=cfg,
        status="draft",
        owner_id=user.id,
    )
    db.add(manual)
    db.commit()
    # 埋点 1002：创建说明书_提交需求
    record_event(db, 1002, manual.id, {"DemandTextLength": len(body.demand_text), "DocID": manual.id})
    return _manual_summary(manual)


@router.get("")
def list_manuals(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    manuals = (
        db.query(Manual)
        .filter((Manual.owner_id.is_(None)) | (Manual.owner_id == user.id))
        .order_by(Manual.created_at.desc())
        .all()
    )
    return {"manuals": [_manual_summary(m) for m in manuals]}


@router.get("/{manual_id}")
def get_manual(manual_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    m = get_manual_or_404(db, manual_id, user)
    return {
        **_manual_summary(m),
        "doc_config": m.doc_config,
        "outline": m.outline,
        "truth_base": m.truth_base,
        "terminology": m.terminology,
        "chapters": [
            {
                "id": c.id,
                "index": c.index,
                "title": c.title,
                "content": c.content,
                "summary": c.summary,
                "suggested_words": c.suggested_words,
                "key_points": c.key_points,
                "status": c.status,
                "source_map": c.source_map,
                "source_refs": c.source_refs,
                "audit_report": c.audit_report,
                "error_msg": c.error_msg,
            }
            for c in sorted(m.chapters, key=lambda c: c.index)
        ],
    }


def _sse_response(coro_factory) -> StreamingResponse:
    """把异步任务包装为 SSE：零到多个事件 → 必有 done / error。"""

    async def gen():
        queue: asyncio.Queue = asyncio.Queue()
        finished = asyncio.Event()

        async def emit(event: dict) -> None:
            await queue.put(event)

        async def runner():
            try:
                await coro_factory(emit)
            except Exception as exc:  # 兜底：任何异常都收敛为 error 事件
                logger.exception("SSE 任务失败")
                await emit(
                    {
                        "type": "error",
                        "error": {
                            "code": exc.code.value if isinstance(exc, AppError) else ErrorCode.INTERNAL_ERROR.value,
                            "message": str(exc) if isinstance(exc, AppError) else type(exc).__name__,
                        },
                    }
                )
            finally:
                finished.set()
                await queue.put(None)

        try:
            task = asyncio.create_task(runner())
        except Exception as exc:  # SDK/初始化阶段的失败也兜底为 error
            yield sse_frame("error", {"error": {"code": ErrorCode.INTERNAL_ERROR.value, "message": str(exc)}})
            return
        while True:
            item = await queue.get()
            if item is None:
                break
            yield sse_frame(item.get("type", "message"), item)
        await task

    return StreamingResponse(gen(), media_type="text/event-stream")


@router.post("/{manual_id}/outline")
def generate_outline(manual_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    manual = get_manual_or_404(db, manual_id, user)
    if manual.status == "generating":
        raise AppError(ErrorCode.INVALID_STATE, "全文生成中，不能重新生成大纲", 409)
    manual.status = "outline_generating"
    db.commit()

    async def task(emit):
        started = time.monotonic()
        from app.core.db import SessionLocal
        from app.services.agents.outline_agent import generate_outline as gen

        try:
            with SessionLocal() as session:
                m = get_manual_or_404(session, manual_id)
                result = await gen(session, m)
            elapsed_ms = int((time.monotonic() - started) * 1000)
            with SessionLocal() as session:
                record_event(
                    session,
                    1003,
                    manual_id,
                    {"GenerationTime": elapsed_ms, "OutlineNodeCount": len(result.full_outline)},
                )
            await emit(
                {
                    "type": "done",
                    "outline": [c.model_dump() for c in result.full_outline],
                    "global_terminology": result.global_terminology,
                    "truth_base_init": result.truth_base_init,
                    "generation_ms": elapsed_ms,
                }
            )
        except Exception as exc:
            with SessionLocal() as session:
                m = get_manual_or_404(session, manual_id)
                m.status = "failed"
                m.error_msg = f"{type(exc).__name__}: {exc}"[:500]
                session.commit()
            raise

    return _sse_response(task)


@router.put("/{manual_id}/outline")
def update_outline(manual_id: int, body: OutlineUpdate, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    manual = get_manual_or_404(db, manual_id, user)
    if manual.status in ("generating", "optimizing"):
        raise AppError(ErrorCode.INVALID_STATE, "生成中不能编辑大纲", 409)
    try:
        validated = OutlineResult(
            full_outline=[{**ch, "chapter_id": i} for i, ch in enumerate(body.outline, start=1)],
            global_terminology=body.terminology,
            truth_base_init=body.truth_base or manual.truth_base or {},
        )
    except ValidationError as exc:
        raise AppError(ErrorCode.INVALID_PARAM, f"大纲格式不合法：{exc.errors()[:2]}", 422)
    manual.outline = [c.model_dump() for c in validated.full_outline]
    manual.truth_base = validated.truth_base_init
    manual.terminology = validated.global_terminology
    manual.status = "outline_ready"

    existing = {c.index: c for c in manual.chapters}
    keep = set()
    for i, ch in enumerate(validated.full_outline, start=1):
        keep.add(i)
        kp = [sub for s in (ch.sections or []) for sub in (s.subsections or [])] or (ch.key_points or [])
        if i in existing:
            row = existing[i]
            row.title = ch.title
            row.suggested_words = ch.suggested_words
            row.key_points = kp
        else:
            db.add(
                Chapter(
                    manual_id=manual.id,
                    index=i,
                    title=ch.title,
                    suggested_words=ch.suggested_words,
                    key_points=kp,
                    status="pending",
                )
            )
    for idx, row in existing.items():
        if idx not in keep:
            db.delete(row)
    db.commit()
    return {"ok": True, "status": manual.status}


@router.post("/{manual_id}/generate")
def generate_manual(manual_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    manual = get_manual_or_404(db, manual_id, user)
    if not manual.outline:
        raise AppError(ErrorCode.INVALID_STATE, "尚未生成并确认大纲", 409)
    if manual.status == "generating":
        raise AppError(ErrorCode.INVALID_STATE, "已在生成中", 409)
    record_event(db, 1004, manual_id, {})

    async def task(emit):
        from app.core.db import SessionLocal
        from app.services.agents.runner import run_generate

        await run_generate(manual_id, emit)
        # 埋点 1005
        with SessionLocal() as session:
            m = get_manual_or_404(session, manual_id)
            total_words = sum(len(c.content or "") for c in m.chapters)
            record_event(session, 1005, manual_id, {"FinalWordCount": total_words})

    return _sse_response(task)


@router.post("/{manual_id}/optimize")
def optimize_manual(manual_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    manual = get_manual_or_404(db, manual_id, user)
    if manual.status != "completed":
        raise AppError(ErrorCode.INVALID_STATE, "仅生成完成的说明书可优化", 409)

    async def task(emit):
        from app.services.agents.runner import run_optimize

        await run_optimize(manual_id, emit)

    return _sse_response(task)


@router.put("/{manual_id}/chapters/{chapter_id}")
def update_chapter(
    manual_id: int,
    chapter_id: int,
    body: ChapterUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    manual = get_manual_or_404(db, manual_id, user)
    if manual.status in ("generating", "optimizing", "outline_generating"):
        raise AppError(ErrorCode.INVALID_STATE, "生成或优化中不能编辑正文", 409)
    chapter = db.get(Chapter, chapter_id)
    if chapter is None or chapter.manual_id != manual_id:
        raise AppError(ErrorCode.NOT_FOUND, "章节不存在", 404)
    chapter.content = body.content
    chapter.source_map = []
    chapter.audit_report = {}
    db.commit()
    return {"ok": True, "content": chapter.content}


@router.get("/{manual_id}/chapters/{chapter_id}/sources")
def chapter_sources(
    manual_id: int,
    chapter_id: int,
    sentence: str = Query(default=""),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    get_manual_or_404(db, manual_id, user)
    chapter = db.get(Chapter, chapter_id)
    if chapter is None or chapter.manual_id != manual_id:
        raise AppError(ErrorCode.NOT_FOUND, "章节不存在", 404)
    refs = lookup_sources(chapter.source_map or [], sentence)
    return {"sentence": sentence, "refs": refs}


@router.post("/{manual_id}/export")
def export_manual(manual_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    manual = get_manual_or_404(db, manual_id, user)
    if not manual.chapters or not any(c.content for c in manual.chapters):
        raise AppError(ErrorCode.INVALID_STATE, "无可导出内容，请先生成全文", 409)
    data = build_docx(manual)
    fname = f"{manual.title or '夹具说明书'}.docx"
    out_dir = get_settings_upload()
    out_path = out_dir / f"{uuid.uuid4().hex}.docx"
    out_path.write_bytes(data)
    storage.put_file(out_path, f"exports/{out_path.name}")  # 云端留副本，实例重建后可恢复
    audit(db, user, "export", "manual", manual_id, {"filename": fname})
    record_event(
        db,
        1006,
        manual_id,
        {
            "ExportFormat": "docx",
            "TimeFromCreation": int((datetime.utcnow() - manual.created_at).total_seconds() * 1000)
            if manual.created_at
            else 0,
        },
    )
    return FileResponse(str(out_path), media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document", filename=fname)


def get_settings_upload():
    from app.core.config import get_settings

    return get_settings().upload_dir_path
