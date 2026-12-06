"""知识库文档：批量上传（后台解析）、列表、软删除。"""
import asyncio
import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, UploadFile
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from app.core import storage
from app.core.config import get_settings
from app.core.db import get_db
from app.core.errors import AppError, ErrorCode
from app.core.logging import logger
from app.models import Document, User
from app.services.ingest.service import ingest_document
from app.services.rag.store import get_store

from app.api.deps import audit, get_current_user

router = APIRouter(prefix="/documents", tags=["documents"])

ALLOWED_EXT = {".pdf", ".docx", ".md", ".markdown"}
MAGIC = {
    ".pdf": b"%PDF",
    ".docx": b"PK\x03\x04",
}


def _detect_type(filename: str, head: bytes) -> str:
    ext = Path(filename).suffix.lower()
    if ext not in ALLOWED_EXT:
        raise AppError(
            ErrorCode.UNSUPPORTED_FORMAT,
            "当前格式不支持，请上传 PDF, Word 或 Markdown",
            415,
        )
    if ext in (".md", ".markdown"):
        return "md"
    magic = MAGIC[ext]
    if head[: len(magic)] != magic:
        raise AppError(ErrorCode.UNSUPPORTED_FORMAT, f"文件内容与扩展名 {ext} 不符（疑似伪造类型）", 415)
    return ext.lstrip(".")


@router.post("")
async def upload_documents(
    files: list[UploadFile] = File(...),
    content_category: str | None = Form(default=None),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    settings = get_settings()
    results = []
    tasks = []
    for f in files:
        filename = Path(f.filename or "unnamed").name  # 去路径，防遍历
        ext = Path(filename).suffix.lower()
        if ext not in ALLOWED_EXT:
            raise AppError(ErrorCode.UNSUPPORTED_FORMAT, f"{filename}：当前格式不支持，请上传 PDF, Word", 415)
        head = await f.read(8)
        await f.seek(0)
        file_type = _detect_type(filename, head)
        content = await f.read()
        size_limit = settings.max_upload_mb * 1024 * 1024
        if len(content) > size_limit:
            raise AppError(
                ErrorCode.FILE_TOO_LARGE,
                f"{filename}：上传失败，最大支持 {settings.max_upload_mb}M 文件",
                413,
            )
        stored = settings.upload_dir_path / f"{uuid.uuid4().hex}{ext}"
        stored.write_bytes(content)
        name = f"uploads/{stored.name}"
        storage.put_file(stored, name)  # 云端留副本，实例重建后可恢复

        doc = Document(
            filename=filename,
            file_path=str(stored),
            file_type=file_type,
            status="parsing",
            owner_id=user.id,
        )
        db.add(doc)
        db.commit()
        audit(db, user, "upload", "document", doc.id, {"filename": filename, "size": len(content)})
        # 后台任务解析（解析失败在文档状态上体现）
        tasks.append(_ingest_guarded(str(stored), name, filename, file_type, content_category, doc))
        results.append({"document_id": doc.id, "filename": filename, "status": "parsing"})
    for t in tasks:
        task = asyncio.create_task(t)
        task.add_done_callback(_BACKGROUND_TASKS.discard)
        _BACKGROUND_TASKS.add(task)
    return {"documents": results}


# 防止后台任务被 GC（"Task was destroyed but it is pending"）
_BACKGROUND_TASKS: set[asyncio.Task] = set()


async def _ingest_guarded(file_path: str, name: str, filename: str, file_type: str, category: str | None, doc: Document) -> None:
    from app.core.db import SessionLocal

    with SessionLocal() as session:
        try:
            # 文件可能在别的实例上（多实例/重建后），确保本地有副本再解析
            local = await run_in_threadpool(storage.ensure_local, name, file_path)
            await run_in_threadpool(
                ingest_document,
                session,
                file_path=str(local),
                filename=filename,
                file_type=file_type,
                content_category=category,
                doc=session.get(Document, doc.id) or doc,
            )
        except Exception as exc:
            logger.warning("文档 %s 解析失败：%s", filename, exc)
            row = session.get(Document, doc.id)
            if row is not None and row.status != "failed":
                row.status = "failed"
                row.error_msg = str(exc)[:500]
                session.commit()


@router.get("")
def list_documents(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    docs = (
        db.query(Document)
        .filter(Document.deleted.is_(False))
        .filter((Document.is_preset.is_(True)) | (Document.owner_id == user.id))
        .order_by(Document.created_at.desc())
        .all()
    )
    return {
        "documents": [
            {
                "id": d.id,
                "filename": d.filename,
                "file_type": d.file_type,
                "status": d.status,
                "error_msg": d.error_msg,
                "is_preset": d.is_preset,
                "created_at": d.created_at.isoformat() if d.created_at else None,
            }
            for d in docs
        ]
    }


@router.delete("/{document_id}")
def delete_document(document_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    doc = db.get(Document, document_id)
    if doc is None or doc.deleted:
        raise AppError(ErrorCode.NOT_FOUND, "文档不存在", 404)
    if doc.is_preset:
        raise AppError(ErrorCode.FORBIDDEN, "预置知识源不可删除", 403)
    if doc.owner_id != user.id:
        audit(db, user, "forbidden", "document", document_id, {"action": "delete"})
        raise AppError(ErrorCode.FORBIDDEN, "无权操作该文档", 403)
    doc.deleted = True
    db.commit()
    audit(db, user, "delete", "document", document_id, {"filename": doc.filename})
    try:
        for row in doc.chunks:
            get_store().delete_document(row.collection, f"doc{doc.id}")
    except Exception:
        logger.warning("删除向量失败 doc=%s（可忽略）", doc.id)
    return {"ok": True}
