"""邀请码登录：换发签名 token（HttpOnly Cookie + 响应体），/me，登出。"""
from fastapi import APIRouter, Depends, Request, Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import SESSION_COOKIE, audit, get_current_user
from app.core.config import get_settings
from app.core.db import get_db
from app.core.errors import AppError, ErrorCode
from app.core.security import issue_token
from app.models import User

router = APIRouter(prefix="/auth", tags=["auth"])


class LoginIn(BaseModel):
    invite_code: str = Field(min_length=1, max_length=64)


def _user_for_code(db: Session, code: str) -> User:
    user = db.query(User).filter(User.username == code).first()
    if user is None:
        user = User(username=code, role="student")
        db.add(user)
        db.commit()
    return user


@router.post("/login")
def login(body: LoginIn, request: Request, response: Response, db: Session = Depends(get_db)):
    code = body.invite_code.strip()
    settings = get_settings()
    if code not in settings.invite_code_list:
        audit(db, None, "login_failed", "invite_code", code, {"reason": "invalid_code"})
        raise AppError(ErrorCode.UNAUTHORIZED, "邀请码无效", 401)
    user = _user_for_code(db, code)
    token = issue_token(user.id)
    response.set_cookie(
        SESSION_COOKIE,
        token,
        max_age=settings.token_ttl_seconds,
        httponly=True,
        samesite="lax",
        secure=settings.is_prod,
    )
    audit(db, user, "login", "user", user.id)
    return {"token": token, "username": user.username, "role": user.role}


@router.get("/me")
def me(user: User = Depends(get_current_user)):
    return {"id": user.id, "username": user.username, "role": user.role}


@router.post("/logout")
def logout(response: Response):
    response.delete_cookie(SESSION_COOKIE)
    return {"ok": True}
