from enum import Enum
from typing import Any

from fastapi import Request
from fastapi.responses import JSONResponse


class ErrorCode(str, Enum):
    INVALID_PARAM = "INVALID_PARAM"
    UNAUTHORIZED = "UNAUTHORIZED"
    FORBIDDEN = "FORBIDDEN"
    UNSUPPORTED_FORMAT = "UNSUPPORTED_FORMAT"
    FILE_TOO_LARGE = "FILE_TOO_LARGE"
    NOT_FOUND = "NOT_FOUND"
    INVALID_STATE = "INVALID_STATE"
    LLM_ERROR = "LLM_ERROR"
    PARSE_ERROR = "PARSE_ERROR"
    INTERNAL_ERROR = "INTERNAL_ERROR"


class AppError(Exception):
    def __init__(self, code: ErrorCode, message: str, http_status: int = 400):
        super().__init__(message)
        self.code = code
        self.message = message
        self.http_status = http_status


def error_body(code: ErrorCode | str, message: str) -> dict[str, Any]:
    value = code.value if isinstance(code, ErrorCode) else str(code)
    body: dict[str, Any] = {"error": {"code": value, "message": message}}
    try:
        from app.core.logging import trace_id_var

        trace_id = trace_id_var.get()
        if trace_id and trace_id != "-":
            body["error"]["requestId"] = trace_id
    except Exception:
        pass
    return body


async def app_error_handler(request: Request, exc: AppError) -> JSONResponse:
    return JSONResponse(status_code=exc.http_status, content=error_body(exc.code, exc.message))


async def unhandled_error_handler(request: Request, exc: Exception) -> JSONResponse:
    from app.core.logging import logger, trace_id_var

    logger.exception("未处理异常 trace_id=%s %s %s", trace_id_var.get(), request.method, request.url.path)
    try:
        import sentry_sdk

        sentry_sdk.capture_exception(exc)
    except Exception:
        pass
    return JSONResponse(
        status_code=500,
        content=error_body(ErrorCode.INTERNAL_ERROR, f"服务器内部错误：{type(exc).__name__}"),
    )
