"""端到端 SSE 链路（LLM 全部 mock）：创建 → 大纲(SSE) → 确认 → 生成(SSE) → 导出。"""
import json

import httpx

OUTLINE_RESP = {
    "full_outline": [
        {"chapter_id": 1, "title": "零件分析", "suggested_words": 500, "key_points": ["零件功用"], "data_source": "internal_rag"},
        {"chapter_id": 2, "title": "夹具设计", "suggested_words": 500, "key_points": ["定位方案"], "data_source": "general_knowledge"},
    ],
    "global_terminology": ["一面两销定位"],
    "truth_base_init": {"hole": "Φ22H12"},
}

CHAPTER_TEXT = (
    "@@@CHAPTER_TITLE@@@\n{title}\n@@@CONTENT@@@\n{body}\n@@@SUMMARY@@@\n摘要\n@@@BRIDGE@@@\n衔接句"
)
AUDIT_RESP = {
    "chapter_index": 1,
    "audit_status": "PASS",
    "critical_count": 0,
    "warning_count": 0,
    "info_count": 0,
    "audit_details": [],
}


def _chat_payload(prompt: str) -> dict:
    if "字数对齐" in prompt:  # 大纲 prompt
        return OUTLINE_RESP
    if "审计对象" in prompt:  # 审计 prompt
        return AUDIT_RESP
    # 正文 prompt
    title = "零件分析" if "零件分析" in prompt else "夹具设计"
    body = f"本章论述{title}。拨叉831003零件，Φ22H12花键底孔。〔来源M1〕" * 10
    return {"text": CHAPTER_TEXT.format(title=title, body=body)}


def _mock_llm(respx_mock):
    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        prompt = body["messages"][0]["content"]
        payload = _chat_payload(prompt)
        if "text" in payload:
            content = payload["text"]
        else:
            content = json.dumps(payload, ensure_ascii=False)
        return httpx.Response(
            200,
            json={
                "choices": [{"index": 0, "message": {"content": content}, "finish_reason": "stop"}],
                "usage": {"prompt_tokens": 10, "completion_tokens": 20, "total_tokens": 30},
            },
        )

    respx_mock.post("https://test.invalid/v1/chat/completions").mock(side_effect=handler)


def _sse_events(client, method, url):
    """发起 SSE 请求并收集 (event, data) 序列。"""
    events = []
    with client.stream(method, url) as resp:
        assert resp.status_code == 200
        buf = ""
        for line in resp.iter_lines():
            if line.startswith("event: "):
                buf = line[7:]
            elif line.startswith("data: "):
                events.append((buf, json.loads(line[6:])))
                buf = ""
    return events


def test_full_pipeline(client, db_session, tmp_path, respx_mock):
    respx = respx_mock
    _mock_llm(respx)
    # 预置知识源（保证 RAG 有素材）
    from app.services.ingest.service import ingest_document

    md = tmp_path / "范例.md"
    md.write_text("# 范例\n\n## 零件分析\n拨叉831003零件，材料HT200，Φ22H12花键底孔，钻-扩-拉工艺。\n", encoding="utf-8")
    ingest_document(db_session, file_path=str(md), filename="范例.md", file_type="md")

    # 创建
    r = client.post("/api/v1/manuals", json={"demand_text": "拨叉831003 钻Φ22花键底孔工序的专用夹具说明书"})
    assert r.status_code == 200
    manual_id = r.json()["id"]

    # 大纲 SSE
    events = _sse_events(client, "POST", f"/api/v1/manuals/{manual_id}/outline")
    types = [e for e, _ in events]
    assert types[-1] == "done"
    done = events[-1][1]
    assert len(done["outline"]) == 2
    assert done["generation_ms"] >= 0

    # 确认大纲（原样回传 + truth_base）
    r = client.put(
        f"/api/v1/manuals/{manual_id}/outline",
        json={"outline": done["outline"], "truth_base": done["truth_base_init"], "terminology": done["global_terminology"]},
    )
    assert r.status_code == 200

    # 生成 SSE
    events = _sse_events(client, "POST", f"/api/v1/manuals/{manual_id}/generate")
    types = [e for e, _ in events]
    assert types[0] == "progress" and types[-1] == "done"
    stages = [d["stage"] for _, d in events if d.get("stage")]
    assert "generating" in stages and "auditing" in stages

    m = client.get(f"/api/v1/manuals/{manual_id}").json()
    assert m["status"] == "completed"
    assert all(c["status"] == "done" for c in m["chapters"])
    assert all("Φ22H12" in c["content"] for c in m["chapters"])  # truth_base 数据原样
    # 溯源：正文有标记句
    assert any(c["source_map"] for c in m["chapters"])

    # 溯源查询接口
    ch1 = m["chapters"][0]
    sent = ch1["source_map"][0]["sentence"] if ch1["source_map"] else None
    if sent:
        r = client.get(f"/api/v1/manuals/{manual_id}/chapters/{ch1['id']}/sources", params={"sentence": sent})
        assert r.status_code == 200
        assert r.json()["refs"]

    # 导出
    r = client.post(f"/api/v1/manuals/{manual_id}/export")
    assert r.status_code == 200
    assert r.content[:2] == b"PK"

    # 埋点已落库
    events_row = client.get("/api/v1/events", params={"doc_id": manual_id}).json()["events"]
    eids = {e["event_id"] for e in events_row}
    assert {1002, 1003, 1004, 1005, 1006} <= eids


def test_sse_error_event(client, db_session, respx_mock):
    respx = respx_mock
    respx.post("https://test.invalid/v1/chat/completions").mock(
        side_effect=httpx.ConnectError("连接失败")
    )
    r = client.post("/api/v1/manuals", json={"demand_text": "测试"})
    manual_id = r.json()["id"]
    # 无大纲直接生成 → 统一错误结构（非 SSE 409）
    r = client.post(f"/api/v1/manuals/{manual_id}/generate")
    assert r.status_code == 409
    assert r.json()["error"]["code"] == "INVALID_STATE"


def test_update_chapter_content(client, db_session):
    from app.models import Chapter, Manual

    manual = Manual(title="测试正文编辑", demand_text="测试", status="completed", owner_id=None)
    db_session.add(manual)
    db_session.flush()
    chapter = Chapter(manual_id=manual.id, index=1, title="第一章", content="旧正文", source_map=[{"sentence": "旧正文", "refs": []}])
    db_session.add(chapter)
    db_session.commit()

    r = client.put(
        f"/api/v1/manuals/{manual.id}/chapters/{chapter.id}",
        json={"content": "1.1 小节\n修改后的正文"},
    )
    assert r.status_code == 200
    detail = client.get(f"/api/v1/manuals/{manual.id}").json()
    assert detail["chapters"][0]["content"] == "1.1 小节\n修改后的正文"
    assert detail["chapters"][0]["source_map"] == []


def test_events_reject_unknown(client):
    r = client.post("/api/v1/events", json={"event_id": 9999})
    assert r.status_code == 400
