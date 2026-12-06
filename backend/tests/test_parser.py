"""模型输出解析：宽容 JSON / 章节四段 / 审计校验。"""
import pytest

from app.services.agents.parser import (
    ParseError,
    parse_audit,
    parse_chapter,
    parse_outline,
)

OUTLINE_JSON = """
{
  "full_outline": [
    {"chapter_id": 1, "title": "零件分析", "suggested_words": 1500, "key_points": ["a"], "data_source": "internal_rag"},
    {"chapter_id": 2, "title": "夹具设计", "suggested_words": 1500, "key_points": [], "data_source": "general_knowledge"}
  ],
  "global_terminology": ["一面两销"],
  "truth_base_init": {"hole": "Φ22H12"}
}
"""


def test_outline_from_fence():
    out = parse_outline("好的，以下是：\n```json\n" + OUTLINE_JSON + "\n```\n以上。")
    assert len(out.full_outline) == 2
    assert out.truth_base_init["hole"] == "Φ22H12"


def test_outline_trailing_comma_tolerant():
    text = '{"full_outline":[{"chapter_id":1,"title":"A","suggested_words":100,},], "global_terminology":[], "truth_base_init":{}}'
    out = parse_outline(text)
    assert out.full_outline[0].title == "A"


def test_outline_invalid_raises():
    with pytest.raises(ParseError):
        parse_outline("完全没有 JSON")
    with pytest.raises(ParseError):
        parse_outline('{"full_outline": []}')  # 空大纲不允许


def test_chapter_four_sections():
    text = (
        "@@@CHAPTER_TITLE@@@\n第一章 零件分析\n@@@CONTENT@@@\n正文内容。" * 10
        + "\n@@@SUMMARY@@@\n本章摘要\n@@@BRIDGE@@@\n衔接句"
    )
    out = parse_chapter(text)
    assert out.title == "第一章 零件分析"
    assert "正文内容" in out.content
    assert out.summary == "本章摘要"
    assert out.bridge == "衔接句"


def test_chapter_fallback_no_delims():
    text = "这是一段很长的正文" * 50
    out = parse_chapter(text)
    assert out.content == text.strip()
    assert not out.title


def test_audit_report():
    text = '{"chapter_index":1,"audit_status":"FAIL","critical_count":1,"warning_count":0,"info_count":-5,'
    text += '"audit_details":[{"severity":"CRITICAL","type":"Data_Conflict","error_segment":"Φ23","truth_source":"Φ22","reason":"数值不符","fix_suggestion":"改Φ22"}]}'
    rep = parse_audit(text)
    assert rep.audit_status == "FAIL"
    assert rep.critical_count == 1
    assert rep.info_count == 0  # 负数被钳到 0
    assert rep.audit_details[0].fix_suggestion == "改Φ22"
