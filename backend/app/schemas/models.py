from typing import Any

from pydantic import BaseModel, Field, field_validator


class OutlineSection(BaseModel):
    title: str = Field(min_length=1)  # 节，如 "1 零件作用"
    subsections: list[str] = Field(default_factory=list)  # 目，如 "1.1 零件结构形状"


class OutlineChapter(BaseModel):
    chapter_id: int
    title: str = Field(min_length=1)
    suggested_words: int = Field(gt=0)
    key_points: list[str] = Field(default_factory=list)
    data_source: str = "general_knowledge"
    sections: list[OutlineSection] = Field(default_factory=list)  # 三级结构（第1~3章必备）


class OutlineResult(BaseModel):
    full_outline: list[OutlineChapter] = Field(min_length=1)
    global_terminology: list[str] = Field(default_factory=list)
    truth_base_init: dict[str, Any] = Field(default_factory=dict)


class AuditDetail(BaseModel):
    severity: str  # CRITICAL / WARNING / INFO
    type: str = "Data_Conflict"
    location: str = ""
    error_segment: str = ""
    truth_source: str = ""
    reason: str = ""
    fix_suggestion: str = ""


class AuditReport(BaseModel):
    chapter_index: int = 0
    audit_status: str = "PASS"
    critical_count: int = 0
    warning_count: int = 0
    info_count: int = 0
    audit_details: list[AuditDetail] = Field(default_factory=list)

    @field_validator("critical_count", "warning_count", "info_count", mode="before")
    @classmethod
    def _neg_to_zero(cls, v):
        try:
            return max(0, int(v))
        except (TypeError, ValueError):
            return 0


class ChapterOutput(BaseModel):
    title: str = ""
    content: str = ""
    summary: str = ""
    bridge: str = ""


class OptimizeOutput(BaseModel):
    content: str
    revision_log: str = ""
