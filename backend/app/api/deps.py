import json

from fastapi import Depends, Request
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.errors import AppError, ErrorCode
from app.core.security import verify_token
from app.models import AuditLog, Event, Manual, User

SESSION_COOKIE = "session"


def _token_from_request(request: Request) -> str | None:
    """依次取：HttpOnly Cookie > Authorization: Bearer > X-Invite-Token（前端本地兜底）。"""
    token = request.cookies.get(SESSION_COOKIE)
    if token:
        return token
    auth = request.headers.get("Authorization", "")
    if auth.startswith("Bearer "):
        return auth[7:].strip()
    return request.headers.get("X-Invite-Token")


def get_current_user(request: Request, db: Session = Depends(get_db)) -> User:
    token = _token_from_request(request)
    user_id = verify_token(token) if token else None
    user = db.get(User, user_id) if user_id else None
    if user is None:
        raise AppError(ErrorCode.UNAUTHORIZED, "未登录或登录已过期", 401)
    return user


def audit(
    db: Session,
    user: User | None,
    action: str,
    target_type: str = "",
    target_id: str = "",
    detail: dict | None = None,
) -> None:
    """登录/权限/上传/删除/导出等敏感操作审计。"""
    db.add(
        AuditLog(
            user_id=user.id if user else None,
            action=action,
            target_type=target_type,
            target_id=str(target_id),
            detail=detail or {},
        )
    )
    db.commit()


def audit_request(request: Request, db: Session, action: str, target_type: str = "", target_id: str = "", detail: dict | None = None) -> None:
    token = _token_from_request(request)
    user_id = verify_token(token) if token else None
    user = db.get(User, user_id) if user_id else None
    audit(db, user, action, target_type, target_id, detail)


def get_manual_or_404(session: Session, manual_id: int, user: User | None = None) -> Manual:
    manual = session.get(Manual, manual_id)
    if manual is None:
        raise AppError(ErrorCode.NOT_FOUND, "说明书不存在", 404)
    if user is not None and manual.owner_id is not None and manual.owner_id != user.id:
        raise AppError(ErrorCode.FORBIDDEN, "无权访问该说明书", 403)
    return manual


def sse_frame(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


def record_event(session: Session, event_id: int, doc_id: int | None, payload: dict | None = None) -> None:
    session.add(Event(event_id=event_id, doc_id=doc_id, payload=payload or {}))
    session.commit()
