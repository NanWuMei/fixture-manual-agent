"use client";

import { Fragment, useEffect, useRef, useState } from "react";
import {
  HARNESS_GATES,
  HARNESS_SCENES,
  HARNESS_STEPS,
  HARNESS_TASKS,
  HARNESS_TASK_TOOLS,
  HARNESS_TOOLS,
  type HarnessScene,
} from "@/lib/harnessArchitecture";

const SCALE_W = 1000;
const SCALE_H = 1192;

/* 固定坐标的连线（viewBox 0 0 1000 1192），与「运行架构.html」一致 */
const WIRES: { pts: number[][]; label?: string; lx?: number; ly?: number; branch?: boolean; noflow?: boolean; orange?: boolean; green?: boolean; dash?: boolean }[] = [
  { pts: [[500, 142], [500, 158]], label: "业务诉求", lx: 512, ly: 152 },
  { pts: [[500, 198], [500, 214]] },
  { pts: [[500, 266], [500, 282]] },
  { pts: [[500, 354], [500, 370]] },
  { pts: [[620, 407], [700, 407]], branch: true, noflow: true, label: "否", lx: 634, ly: 400 },
  { pts: [[500, 444], [500, 480]], branch: true, label: "是 · 需要工具", lx: 512, ly: 468 },
  { pts: [[500, 576], [500, 588]] },
  { pts: [[52, 810], [22, 810], [22, 240], [380, 240]], orange: true, dash: true, label: "tool_result 回灌 messages", lx: 34, ly: 232 },
  { pts: [[500, 992], [500, 1026]], green: true, dash: true },
];

interface HarnessArchitectureProps {
  /** 产品当前运行到的场景（1-4）；null 表示不自动切换 */
  activeScene?: number | null;
}

export function HarnessArchitecture({ activeScene = null }: HarnessArchitectureProps) {
  const [scene, setScene] = useState<number | null>(null); // null = 整体分层
  const [playing, setPlaying] = useState(false);
  const [scale, setScale] = useState(1);
  const viewportRef = useRef<HTMLDivElement>(null);
  const rootRef = useRef<HTMLElement>(null);
  const playIdxRef = useRef(1);
  const lastAutoRef = useRef<number | null>(null);

  const current: HarnessScene | null = scene != null ? (HARNESS_SCENES.find((s) => s.key === scene) ?? null) : null;
  const toolHit = current ? new Set(current.tools) : null;
  const taskHit = current ? new Set(current.tasks) : null;

  // 外部联动：产品运行到某场景时自动切换；用户仍可手动点击覆盖
  useEffect(() => {
    if (activeScene == null) {
      lastAutoRef.current = null;
      return;
    }
    if (activeScene === lastAutoRef.current) return;
    lastAutoRef.current = activeScene;
    setPlaying(false);
    setScene(activeScene);
    const el = rootRef.current;
    if (el && el.offsetParent !== null) {
      el.scrollIntoView({ behavior: "smooth", block: "nearest" });
    }
  }, [activeScene]);

  // 自适应缩放：窄容器按比例缩小，最小 0.42，再小则横向滚动
  useEffect(() => {
    const vp = viewportRef.current;
    if (!vp) return;
    const measure = () => {
      const w = vp.clientWidth;
      setScale(w >= SCALE_W ? 1 : Math.max(0.42, w / SCALE_W));
    };
    measure();
    const ro = new ResizeObserver(measure);
    ro.observe(vp);
    return () => ro.disconnect();
  }, []);

  // 自动演示：循环切换四个场景
  useEffect(() => {
    if (!playing) return;
    const timer = setInterval(() => {
      setScene(playIdxRef.current);
      playIdxRef.current = playIdxRef.current >= 4 ? 1 : playIdxRef.current + 1;
    }, 3600);
    return () => clearInterval(timer);
  }, [playing]);

  const toggleStep = (k: number) => {
    setPlaying(false);
    playIdxRef.current = k >= 4 ? 1 : k + 1;
    setScene((prev) => (prev === k ? null : k));
  };

  const startPlay = () => {
    if (playing) {
      setPlaying(false);
      return;
    }
    playIdxRef.current = 1;
    setPlaying(true);
    setScene(1);
  };

  return (
    <section ref={rootRef} className="ha-root card" aria-label="运行架构">
      <header className="ha-head">
        <div className="ha-head-txt">
          <h2 className="ha-title">运行架构</h2>
          <span className="ha-sub">点一步看全流程；产品运行到哪个功能，对应链路自动亮起</span>
        </div>
        <button type="button" className={`ha-play${playing ? " playing" : ""}`} onClick={startPlay}>
          {playing ? "⏸ 暂停" : "▶ 自动演示"}
        </button>
      </header>

      <div ref={viewportRef} className="ha-viewport">
        <div className="ha-scaler" style={{ width: SCALE_W * scale, height: SCALE_H * scale }}>
          <div className="ha-stage" style={{ transform: `scale(${scale})` }} aria-live="polite">
            {/* 连线 */}
            <svg className="ha-wires" viewBox={`0 0 ${SCALE_W} ${SCALE_H}`} aria-hidden>
              <defs>
                <marker id="ha-arw" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="7" markerHeight="7" orient="auto">
                  <path d="M 1 1 L 7 4 L 1 7 z" fill="#2b62e8" />
                </marker>
                <marker id="ha-arw-orange" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="7" markerHeight="7" orient="auto">
                  <path d="M 1 1 L 7 4 L 1 7 z" fill="#d97706" />
                </marker>
                <marker id="ha-arw-green" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="7" markerHeight="7" orient="auto">
                  <path d="M 1 1 L 7 4 L 1 7 z" fill="#14b8a6" />
                </marker>
              </defs>
              {WIRES.map((w, i) => {
                const d = "M " + w.pts.map((q) => q[0] + " " + q[1]).join(" L ");
                const cls = ["ha-wire"];
                if (w.orange) cls.push("orange");
                if (w.green) cls.push("green");
                if (w.dash) cls.push("dash");
                if (current && !w.noflow) cls.push("flow");
                const mk = w.orange ? "ha-arw-orange" : w.green ? "ha-arw-green" : "ha-arw";
                return (
                  <g key={i}>
                    <path className={cls.join(" ")} d={d} markerEnd={`url(#${mk})`} />
                    {w.label && (
                      <text x={w.lx} y={w.ly} className={`ha-wlabel${w.branch ? " branch" : ""}`}>
                        {w.label}
                      </text>
                    )}
                  </g>
                );
              })}
            </svg>

            {/* 宿主虚线框 */}
            <div className="ha-harness">
              <div className="ha-h-title">S15 · 集成 Harness（宿主）</div>
            </div>

            {/* 前端四步主线 */}
            <div className="ha-band-fe">
              <div className="ha-fe-title">
                <span>前端产品层 · 四步主线（点一步看全流程）</span>
              </div>
              <div className="ha-steps">
                {HARNESS_STEPS.map((s, i) => (
                  <Fragment key={s.key}>
                    {i > 0 && <span className="ha-step-arrow">›</span>}
                    <button
                      type="button"
                      className={`ha-step${scene === s.key ? " active" : current ? " dim" : ""}`}
                      aria-pressed={scene === s.key}
                      onClick={() => toggleStep(s.key)}
                    >
                      <span className="ha-n">STEP {s.key}</span>
                      <span className="ha-t">{s.title}</span>
                      <span className="ha-d">{s.desc}</span>
                    </button>
                  </Fragment>
                ))}
              </div>
            </div>

            {/* 主干循环（场景切换时依次脉冲，用 key 重挂载触发动画） */}
            <div key={scene ?? "all"} className="ha-loop">
              <div className={`ha-node ask${current ? " flash" : ""}`} style={{ left: 400, top: 158, width: 200, height: 40, animationDelay: "0ms" }}>
                <span className="ha-t">用户发起任务</span>
              </div>
              <div className={`ha-node msgs${current ? " flash" : ""}`} style={{ left: 380, top: 214, width: 240, height: 52, animationDelay: "110ms" }}>
                <span className="ha-t">messages[]</span>
                <span className="ha-s">资料 · 检索片段 · 大纲 · 草稿 · 反馈</span>
              </div>
              <div className={`ha-node llm${current ? " flash" : ""}`} style={{ left: 360, top: 282, width: 280, height: 72, animationDelay: "220ms" }}>
                <span className="ha-code">S1 · Agent Loop</span>
                <span className="ha-t">大模型（LLM）</span>
                <span className="ha-s">读上下文，判断需不需要调工具</span>
              </div>
              <div className={`ha-diamond${current ? " flash" : ""}`} style={{ left: 380, top: 370, width: 240, height: 74, animationDelay: "330ms" }}>
                <div className="ha-inner">
                  <div className="ha-t">出现 tool_use？</div>
                  <div className="ha-s">需要调用业务工具</div>
                </div>
              </div>
              <div className={`ha-node done${current ? " on flash" : ""}`} style={{ left: 700, top: 379, width: 180, height: 56, animationDelay: "440ms" }}>
                <span className="ha-t">交给前端</span>
                <span className="ha-s">大纲/章节/成稿/文件</span>
              </div>
            </div>

            {/* S3 权限闸门 */}
            <div className={`ha-box-perm${current ? " on" : ""}`}>
              <div className="ha-b-title">S3 · Permission</div>
              <div className="ha-permgrid">
                {HARNESS_GATES.map((g) => {
                  const state = current ? (current.hitGate === g.id ? "hit" : "pass") : "";
                  return (
                    <div key={g.id} className={`ha-gate g${g.id}${state ? ` ${state}` : ""}`}>
                      <span className="ha-gn">{g.name}</span>
                      <span className="ha-gt">{g.desc}</span>
                    </div>
                  );
                })}
              </div>
              <div className={`ha-perm-res${current && current.ok ? " ok" : ""}`}>
                {current ? <span dangerouslySetInnerHTML={{ __html: current.gateResult }} /> : "选一步，看它停在哪道闸门"}
              </div>
            </div>

            {/* S2 工具池 */}
            <div className={`ha-toolpool${current ? " on" : ""}`}>
              <div className="ha-b-title">S2 · Tool Use｜统一工具池</div>
              <div className="ha-mhead">
                <div className="ha-mname">工具</div>
                <div className={`ha-mch${current && scene === 1 ? " on" : ""}`}>① 新建</div>
                <div className={`ha-mch${current && scene === 2 ? " on" : ""}`}>② 大纲</div>
                <div className={`ha-mch${current && scene === 3 ? " on" : ""}`}>③ 撰写</div>
                <div className={`ha-mch${current && scene === 4 ? " on" : ""}`}>④ 导出</div>
              </div>
              {HARNESS_TOOLS.map((tool) => {
                const dim = !!current && !toolHit?.has(tool.id);
                return (
                  <div key={tool.id} className={`ha-mrow${dim ? " dim" : ""}`}>
                    <div className="ha-tn">
                      <span className="ha-b">
                        {tool.name}
                        <em>{tool.cn}</em>
                        {tool.reuse && <span className="ha-reuse">{tool.reuse}</span>}
                      </span>
                      <span className="ha-s">{tool.desc}</span>
                    </div>
                    {[1, 2, 3, 4].map((col) => {
                      const fill = tool.cols.includes(col);
                      const on = !!current && toolHit?.has(tool.id) && scene === col;
                      return (
                        <div key={col} className="ha-cell">
                          <span className={`ha-dot${fill ? " fill" : ""}${on ? " on" : ""}`} />
                        </div>
                      );
                    })}
                  </div>
                );
              })}
              <div className="ha-mfoot">底层能力：向量检索（Chroma）· 本地文件读写 · SQLite / Chroma 读写 · 来源页码元数据</div>
            </div>

            {/* S10 任务链 */}
            <div className={`ha-box-s10${current ? " on" : ""}`}>
              <h4 className="ha-s10-title">S10 · Task System — 四步落成四个任务</h4>
              <div className="ha-tchain">
                {HARNESS_TASKS.map((t) => {
                  const state = current ? (t.id < scene! ? "done" : t.id === scene ? "cur" : "") : "";
                  return (
                    <div key={t.id} className={`ha-tcard${state ? ` ${state}` : ""}`}>
                      <span className={`ha-tstate${state === "done" ? " done" : state === "cur" ? " run" : " pending"}`}>
                        {state === "done" ? "completed" : state === "cur" ? "in_progress" : "pending"}
                      </span>
                      <div className="ha-tl">
                        <span className="ha-tid">{t.tid}</span>
                        <b>{t.title}</b>
                      </div>
                      <div className="ha-tm">{t.meta}</div>
                    </div>
                  );
                })}
              </div>
              <div className="ha-s10grid">
                {HARNESS_TASK_TOOLS.map((t) => {
                  const on = !!current && taskHit?.has(t.id);
                  return (
                    <div key={t.id} className={`ha-ttool${on ? " on" : ""}`}>
                      <b>{t.name}</b>
                      <span>{t.desc}</span>
                    </div>
                  );
                })}
              </div>
            </div>
          </div>
        </div>
      </div>

      {current && (
        <div className="ha-readout">
          <p className="ha-path">
            <span className="ha-step-tag">{current.key}</span>
            {current.title}
            <span className="ha-path-note">—— {current.note}</span>
          </p>
        </div>
      )}
    </section>
  );
}
