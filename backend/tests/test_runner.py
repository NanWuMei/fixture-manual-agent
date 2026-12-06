"""状态机：合法迁移、非法迁移拒绝、中断恢复不重复生成。"""
import pytest

from app.core.errors import AppError
from app.models import Chapter, Manual
from app.schemas import AuditReport
from app.services.agents import runner


def _manual(db_session, chapters=2):
    m = Manual(
        title="测试说明书",
        demand_text="拨叉831003 钻Φ22花键底孔",
        doc_config={"target_words": 3000},
        outline=[
            {"chapter_id": i, "title": f"第{i}章", "suggested_words": 1500, "key_points": [], "data_source": "general_knowledge"}
            for i in range(1, chapters + 1)
        ],
        truth_base={},
        status="outline_ready",
    )
    db_session.add(m)
    db_session.flush()
    for i in range(1, chapters + 1):
        db_session.add(Chapter(manual_id=m.id, index=i, title=f"第{i}章", status="pending"))
    db_session.commit()
    return m


def _fake_agents(monkeypatch, calls):
    async def fake_chapter(session, manual, chapter):
        calls.append(("chapter", chapter.index))
        chapter.content = f"第{chapter.index}章正文内容。" * 20
        chapter.summary = "摘要"
        chapter.bridge = "衔接"
        session.commit()

    async def fake_audit(session, manual, chapter):
        calls.append(("audit", chapter.index))
        return AuditReport(chapter_index=chapter.index, audit_status="PASS")

    monkeypatch.setattr("app.services.agents.chapter_agent.generate_chapter", fake_chapter)
    monkeypatch.setattr("app.services.agents.audit_agent.audit_chapter", fake_audit)


def _collect(events):
    async def emit(e):
        events.append(e)

    return emit


async def test_full_run(db_session, monkeypatch):
    m = _manual(db_session)
    calls = []
    _fake_agents(monkeypatch, calls)
    events = []
    await runner.run_generate(m.id, _collect(events))
    db_session.refresh(m)
    assert m.status == "completed"
    assert all(c.status == "done" for c in m.chapters)
    assert all(c.content for c in m.chapters)
    # 每章 generating + auditing + done 三个 progress 事件
    progress = [e for e in events if e["type"] == "progress"]
    assert len(progress) == 6
    assert events[-1]["type"] == "done"
    assert ("chapter", 1) in calls and ("chapter", 2) in calls


async def test_resume_skips_done(db_session, monkeypatch):
    m = _manual(db_session)
    calls = []
    _fake_agents(monkeypatch, calls)
    # 第一章已完成
    ch1 = db_session.query(Chapter).filter(Chapter.manual_id == m.id, Chapter.index == 1).one()
    ch1.status = "done"
    ch1.content = "已有内容，不得重复生成"
    db_session.commit()

    await runner.run_generate(m.id, None)
    db_session.refresh(m)
    assert m.status == "completed"
    assert ("chapter", 1) not in calls
    assert ("chapter", 2) in calls
    db_session.refresh(ch1)
    assert ch1.content == "已有内容，不得重复生成"


async def test_generate_without_outline_rejected(db_session, monkeypatch):
    m = _manual(db_session)
    m.outline = []
    db_session.commit()
    with pytest.raises(AppError):
        await runner.run_generate(m.id, None)


async def test_chapter_failure_marks_failed(db_session, monkeypatch):
    m = _manual(db_session)

    async def boom(session, manual, chapter):
        raise RuntimeError("模型炸了")

    monkeypatch.setattr("app.services.agents.chapter_agent.generate_chapter", boom)
    events = []
    with pytest.raises(RuntimeError):
        await runner.run_generate(m.id, _collect(events))
    db_session.refresh(m)
    assert m.status == "failed"
    assert events[-1]["type"] == "error"
    assert events[-1]["error"]["code"]
