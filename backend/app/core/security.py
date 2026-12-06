"""邀请码登录的轻量 token：HMAC 签名，无状态，适配 veFaaS 多实例。"""
import base64
import hashlib
import hmac
import time

from app.core.config import get_settings


def _b64e(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _b64d(s: str) -> bytes:
    pad = "=" * (-len(s) % 4)
    return base64.urlsafe_b64decode(s + pad)


def issue_token(user_id: int) -> str:
    settings = get_settings()
    exp = int(time.time()) + settings.token_ttl_seconds
    payload = _b64e(f"{user_id}:{exp}".encode())
    sig = hmac.new(settings.token_secret.encode(), payload.encode(), hashlib.sha256).hexdigest()
    return f"{payload}.{sig}"


def verify_token(token: str) -> int | None:
    """返回 user_id；签名不符或过期返回 None。"""
    settings = get_settings()
    try:
        payload, sig = token.rsplit(".", 1)
    except ValueError:
        return None
    expect = hmac.new(settings.token_secret.encode(), payload.encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expect, sig):
        return None
    try:
        user_id, exp = _b64d(payload).decode().split(":")
        if int(exp) < time.time():
            return None
        return int(user_id)
    except (ValueError, UnicodeDecodeError):
        return None
