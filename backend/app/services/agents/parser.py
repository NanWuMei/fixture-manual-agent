"""模型输出解析：宽容兼容多种等价格式 + Pydantic 强校验。"""
import json
import re

from pydantic import BaseModel, ValidationError

from app.core.errors import AppError, ErrorCode
from app.core.logging import logger
from app.schemas.models import (
    AuditReport,
    ChapterOutput,
    OptimizeOutput,
    OutlineResult,
)

_JSON_FENCE = re.compile(r"```(?:json)?\s*(.*?)```", re.S)


class ParseError(AppError):
    def __init__(self, what: str):
        super().__init__(ErrorCode.PARSE_ERROR, f"模型输出解析失败：{what}", http_status=502)


def _extract_json(text: str) -> str:
    """从模型输出中定位 JSON 片段：优先代码块，其次第一个 '{' 至最后一个 '}'。"""
    m = _JSON_FENCE.search(text)
    if m:
        return m.group(1).strip()
    start = text.find("{")
    end = text.rfind("}")
    if start == -1 or end == -1 or end <= start:
        raise ParseError("未找到 JSON 结构")
    return text[start : end + 1]


def parse_model_json(text: str, schema: type[BaseModel]) -> BaseModel:
    raw = _extract_json(text)
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        # 宽容修复：去除尾逗号、单引号包裹键
        repaired = re.sub(r",\s*([}\]])", r"\1", raw).replace("'", '"')
        try:
            data = json.loads(repaired)
        except json.JSONDecodeError as exc:
            raise ParseError(f"JSON 非法：{exc}") from exc
    try:
        return schema.model_validate(data)
    except ValidationError as exc:
        raise ParseError(f"字段校验不通过：{exc.errors()[:3]}") from exc


def parse_outline(text: str) -> OutlineResult:
    return parse_model_json(text, OutlineResult)  # type: ignore[return-value]


def parse_audit(text: str) -> AuditReport:
    return parse_model_json(text, AuditReport)  # type: ignore[return-value]


_DELIM = "@@@"


def _split_delimited(text: str, keys: list[str]) -> dict[str, str]:
    """按 @@@KEY@@@ 分隔符切分；缺失分隔符时尝试回退解析。"""
    parts: dict[str, str] = {}
    pattern = re.compile(r"@@@([A-Z_]+)@@@")
    matches = list(pattern.finditer(text))
    for i, m in enumerate(matches):
        key = m.group(1)
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        parts[key] = text[m.end() : end].strip()
    if not all(k in parts for k in keys):
        raise ParseError(f"分隔符不完整，期望 {keys}，实际 {list(parts)}")
    return parts


def parse_chapter(text: str) -> ChapterOutput:
    try:
        parts = _split_delimited(text, ["CHAPTER_TITLE", "CONTENT", "SUMMARY", "BRIDGE"])
        return ChapterOutput(
            title=parts["CHAPTER_TITLE"].strip().strip("# ").strip(),
            content=parts["CONTENT"].strip(),
            summary=parts["SUMMARY"].strip(),
            bridge=parts["BRIDGE"].strip(),
        )
    except ParseError:
        # 回退：无分隔符时，把全文当正文，摘要/衔接句留空
        stripped = text.strip()
        if len(stripped) >= 100:
            logger.warning("章节输出缺分隔符，全文作为正文处理")
            return ChapterOutput(title="", content=stripped, summary="", bridge="")
        raise


def parse_optimize(text: str) -> OptimizeOutput:
    try:
        parts = _split_delimited(text, ["OPTIMIZED", "REVISION_LOG"])
        return OptimizeOutput(content=parts["OPTIMIZED"].strip(), revision_log=parts["REVISION_LOG"].strip())
    except ParseError:
        stripped = text.strip()
        if len(stripped) >= 100:
            return OptimizeOutput(content=stripped, revision_log="")
        raise
