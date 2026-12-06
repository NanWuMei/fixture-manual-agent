# -*- coding: utf-8 -*-
"""阶段1真实冒烟：完整链路过一遍并记录性能。输出用 UTF-8 写文件避免控制台乱码。"""
import json
import time
import urllib.request

BASE = "http://localhost:8000/api/v1"
OUT = []


def log(msg):
    OUT.append(msg)
    print(msg)


def post(path, payload=None):
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    req = urllib.request.Request(
        BASE + path, data=data, method="POST",
        headers={"Content-Type": "application/json"} if data else {},
    )
    return json.loads(urllib.request.urlopen(req, timeout=600).read().decode("utf-8"))


def sse(path):
    req = urllib.request.Request(BASE + path, method="POST")
    t0 = time.time()
    resp = urllib.request.urlopen(req, timeout=900)
    events, ev = [], None
    for raw in resp:
        line = raw.decode("utf-8").strip()
        if line.startswith("event: "):
            ev = line[7:]
        elif line.startswith("data: ") and ev:
            events.append((ev, json.loads(line[6:])))
            ev = None
    return events, time.time() - t0


# 1. 创建
t0 = time.time()
m = post("/manuals", {"demand_text": "拨叉831003 钻Φ22花键底孔工序的专用夹具说明书", "target_words": 6000})
log(f"[1] 创建 manual id={m['id']} status={m['status']}")

# 2. 大纲 SSE（验收 ≤10s）
events, el = sse(f"/manuals/{m['id']}/outline")
done = [d for e, d in events if e == "done"]
assert done, f"大纲生成失败: {events}"
d = done[0]
log(f"[2] 大纲生成: {d['generation_ms']}ms（端到端 {el:.1f}s，要求≤10s）章节数={len(d['outline'])}")
log("    章节: " + " | ".join(c["title"] for c in d["outline"]))
log(f"    术语: {d['global_terminology']}")
log(f"    truth_base: {json.dumps(d['truth_base_init'], ensure_ascii=False)[:200]}")

# 3. 确认大纲
req = urllib.request.Request(
    f"{BASE}/manuals/{m['id']}/outline", method="PUT",
    data=json.dumps({
        "outline": d["outline"],
        "truth_base": d["truth_base_init"],
        "terminology": d["global_terminology"],
    }).encode("utf-8"),
    headers={"Content-Type": "application/json"},
)
log(f"[3] 确认大纲: {urllib.request.urlopen(req, timeout=60).read().decode('utf-8')}")

# 4. 全文生成 SSE
t0 = time.time()
events, el = sse(f"/manuals/{m['id']}/generate")
types = [e for e, _ in events]
log(f"[4] 生成事件序列: {types[:5]}... 共{len(events)}个事件（端到端 {el:.1f}s）")
for e, d2 in events:
    if e == "progress" and d2.get("stage") == "done":
        log(f"    第{d2['chapter_index']}章完成 audit={d2.get('audit_status')} critical={d2.get('critical_count')}")

m2 = json.loads(urllib.request.urlopen(f"{BASE}/manuals/{m['id']}", timeout=60).read().decode("utf-8"))
total_words = sum(len(c["content"]) for c in m2["chapters"])
log(f"[5] manual status={m2['status']} 总字数={total_words} 章节状态={[c['status'] for c in m2['chapters']]}")
marked = sum(len(c["source_map"]) for c in m2["chapters"])
log(f"[6] 溯源标注句数: {marked}（人工抽检对象）")
ch1 = m2["chapters"][0]
if ch1["source_map"]:
    s = ch1["source_map"][0]["sentence"]
    r = json.loads(urllib.request.urlopen(
        f"{BASE}/manuals/{m['id']}/chapters/{ch1['id']}/sources?sentence={urllib.request.quote(s)}",
        timeout=60).read().decode("utf-8"))
    log(f"[7] 溯源示例: {s[:40]}... → {json.dumps(r['refs'], ensure_ascii=False)[:200]}")

# 8. 导出
resp = urllib.request.urlopen(urllib.request.Request(f"{BASE}/manuals/{m['id']}/export", method="POST"), timeout=120)
data = resp.read()
open(r"P:\个人项目\fixture-manual-agent\冒烟导出.docx", "wb").write(data)
log(f"[8] 导出 docx: {len(data)} bytes → 冒烟导出.docx")

# 9. 埋点
evs = json.loads(urllib.request.urlopen(f"{BASE}/events?doc_id={m['id']}", timeout=60).read().decode("utf-8"))["events"]
log("[9] 埋点: " + ", ".join(f"{e['event_id']}({json.dumps(e['payload'], ensure_ascii=False)[:60]})" for e in evs))

with open(r"P:\个人项目\fixture-manual-agent\冒烟记录.txt", "w", encoding="utf-8") as f:
    f.write("\n".join(OUT))
print("DONE")
