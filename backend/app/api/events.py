"""埋点上报与查询。"""
from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.models import Event, Manual, User

from app.api.deps import get_current_user

router = APIRouter(prefix="/events", tags=["events"])

ALLOWED_EVENTS = {1001, 1002, 1003, 1004, 1005, 1006, 1202}


class EventIn(BaseModel):
    event_id: int
    doc_id: int | None = None
    payload: dict = Field(default_factory=dict)


@router.post("")
def report_event(body: EventIn, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    if body.event_id not in ALLOWED_EVENTS:
        from app.core.errors import AppError, ErrorCode

        raise AppError(ErrorCode.INVALID_PARAM, f"未知埋点事件：{body.event_id}", 400)
    db.add(Event(event_id=body.event_id, doc_id=body.doc_id, payload=body.payload))
    db.commit()
    return {"ok": True}


@router.get("")
def list_events(doc_id: int | None = Query(default=None), db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    # 数据隔离：只能看到自己说明书（及公共预置）相关埋点
    visible = db.query(Manual.id).filter((Manual.owner_id.is_(None)) | (Manual.owner_id == user.id))
    q = db.query(Event).filter((Event.doc_id.is_(None)) | (Event.doc_id.in_(visible))).order_by(Event.created_at.asc())
    if doc_id is not None:
        q = q.filter(Event.doc_id == doc_id)
    rows = q.all()
    return {
        "events": [
            {
                "id": e.id,
                "event_id": e.event_id,
                "doc_id": e.doc_id,
                "payload": e.payload,
                "created_at": e.created_at.isoformat() if e.created_at else None,
            }
            for e in rows
        ]
    }
