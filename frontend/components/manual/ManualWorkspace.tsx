"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import {
  CheckCircle2,
  ClipboardCopy,
  Download,
  ListTree,
  Sparkles,
  Wand2,
  XCircle,
} from "lucide-react";
import { ChapterView } from "@/components/manual/ChapterView";
import { FeedbackModal } from "@/components/manual/FeedbackModal";
import { HarnessArchitecture } from "@/components/manual/HarnessArchitecture";
import { OptimizeModal } from "@/components/manual/OptimizeModal";
import { OutlineTree } from "@/components/manual/OutlineTree";
import { StatusBadge } from "@/components/ui/StatusBadge";
import { api, AppError } from "@/lib/api";
import { getSession } from "@/lib/auth";
import { getHarnessScene } from "@/lib/harnessArchitecture";
import { canResume, mapStatus } from "@/lib/status";
import { postSSE } from "@/lib/stream";
import type { ManualDetail, OutlineChapter, SseDone, SseProgress } from "@/lib/types";

export function ManualWorkspace({ manualId }: { manualId: number }) {
  const [manual, setManual] = useState<ManualDetail | null>(null);
  const [outline, setOutline] = useState<OutlineChapter[]>([]);
  const [outlineDirty, setOutlineDirty] = useState(false);
  const [activeChapter, setActiveChapter] = useState<number | null>(null);
  const [progressText, setProgressText] = useState("");
  const [errorMsg, setErrorMsg] = useState("");
  const [outlineBusy, setOutlineBusy] = useState(false);
  const [genBusy, setGenBusy] = useState(false);
  const [optBusy, setOptBusy] = useState(false);
  const [exportBusy, setExportBusy] = useState(false);
  const [feedbackOpen, setFeedbackOpen] = useState(false);
  const [optimizeStats, setOptimizeStats] = useState<{
    terminologyUnified: number;
    formatFixed: number;
    elapsed: number;
  } | null>(null);
  const [mobileNavOpen, setMobileNavOpen] = useState(false);
  // 防重复提交：任务进行中忽略重复点击
  const runningRef = useRef(false);

  const status = mapStatus(manual?.status);
  const running = status === "running" || status === "submitting";

  const load = useCallback(async () => {
    try {
      const m = await api<ManualDetail>(`/manuals/${manualId}`);
      setManual(m);
      setOutline((prev) => (outlineDirty ? prev : m.outline));
      setActiveChapter((prev) =>
        prev !== null && m.chapters.some((c) => c.id === prev)
          ? prev
          : (m.chapters[0]?.id ?? null),
      );
      setErrorMsg(m.status === "failed" ? (m.error_msg ?? "生成失败") : "");
      return m;
    } catch (err) {
      setErrorMsg(err instanceof AppError ? err.userMessage : "加载失败");
      return null;
    }
  }, [manualId, outlineDirty]);

  useEffect(() => {
    if (!getSession()) {
      window.location.href = "/login";
      return;
    }
    load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [manualId]);

  // 运行中轮询：刷新/断网重开后按真实状态恢复，不盲目重建任务
  useEffect(() => {
    if (!running) return;
    const timer = setInterval(load, 5000);
    return () => clearInterval(timer);
  }, [running, load]);

  // 未登录直接访问：显示跳转提示（避免永远卡在"加载中"）
  if (typeof window !== "undefined" && !getSession()) {
    return <p className="py-10 text-center text-sm text-gray-400">正在跳转登录页…</p>;
  }

  const saveOutline = async (next: OutlineChapter[]) => {
    setOutline(next);
    setOutlineDirty(true);
  };

  const persistOutline = async () => {
    if (!manual) return;
    try {
      await api(`/manuals/${manualId}/outline`, {
        method: "PUT",
        body: { outline, truth_base: manual.truth_base, terminology: manual.terminology },
      });
      setOutlineDirty(false);
      return true;
    } catch (err) {
      setErrorMsg(err instanceof AppError ? err.userMessage : "大纲保存失败");
      return false;
    }
  };

  const generateOutline = async () => {
    if (runningRef.current) return;
    runningRef.current = true;
    setOutlineBusy(true);
    setErrorMsg("");
    try {
      await postSSE(`/manuals/${manualId}/outline`, (ev) => {
        if (ev.type === "done") {
          const d = ev as SseDone;
          if (d.outline) setOutline(d.outline);
          setOutlineDirty(true);
        }
        if (ev.type === "error") setErrorMsg(ev.error.message);
      });
      await load();
    } catch (err) {
      setErrorMsg(err instanceof AppError ? err.userMessage : "大纲生成失败");
    } finally {
      setOutlineBusy(false);
      runningRef.current = false;
    }
  };

  const generateAll = async () => {
    if (runningRef.current) return;
    // 先把大纲改动落库，再启动生成
    if (!(await persistOutline())) return;
    runningRef.current = true;
    setGenBusy(true);
    setErrorMsg("");
    try {
      await postSSE(`/manuals/${manualId}/generate`, (ev) => {
        if (ev.type === "progress") {
          const p = ev as SseProgress;
          if (p.stage === "generating") {
            setProgressText(`正在生成：第${p.chapter_index}章 ${p.chapter_title}…`);
          } else if (p.stage === "auditing") {
            setProgressText(`第${p.chapter_index}章纠错审计中…`);
          }
          void load(); // 章节完成即刷新（节流由轮询兜底）
        }
        if (ev.type === "done") {
          setProgressText("");
        }
        if (ev.type === "error") setErrorMsg(ev.error.message);
      });
      await load();
    } catch (err) {
      setErrorMsg(err instanceof AppError ? err.userMessage : "生成失败");
    } finally {
      setGenBusy(false);
      runningRef.current = false;
    }
  };

  const optimizeAll = async () => {
    if (runningRef.current) return;
    runningRef.current = true;
    setOptBusy(true);
    try {
      await postSSE(`/manuals/${manualId}/optimize`, (ev) => {
        if (ev.type === "progress") {
          const p = ev as SseProgress;
          setProgressText(`正在优化：第${p.chapter_index}章 ${p.chapter_title}`);
        }
        if (ev.type === "done") {
          const d = ev as SseDone;
          setOptimizeStats({
            terminologyUnified: d.terminology_unified ?? 0,
            formatFixed: d.format_fixed ?? 0,
            elapsed: (d.total_ms ?? 0) / 1000,
          });
          setProgressText("");
        }
        if (ev.type === "error") setErrorMsg(ev.error.message);
      });
      await load();
    } catch (err) {
      setErrorMsg(err instanceof AppError ? err.userMessage : "优化失败");
    } finally {
      setOptBusy(false);
      runningRef.current = false;
    }
  };

  const saveChapter = async (chapterId: number, content: string) => {
    try {
      await api(`/manuals/${manualId}/chapters/${chapterId}`, {
        method: "PUT",
        body: { content },
      });
      setManual((current) =>
        current
          ? {
              ...current,
              chapters: current.chapters.map((chapter) =>
                chapter.id === chapterId
                  ? { ...chapter, content, source_map: [], audit_report: null }
                  : chapter,
              ),
            }
          : current,
      );
      setProgressText("正文修改已保存");
      setTimeout(() => setProgressText(""), 2000);
      return true;
    } catch (err) {
      setErrorMsg(err instanceof AppError ? err.userMessage : "正文保存失败");
      return false;
    }
  };

  const exportDocx = async () => {
    if (runningRef.current) return;
    runningRef.current = true;
    setExportBusy(true);
    try {
      const resp = await fetch(`/api/v1/manuals/${manualId}/export`, { method: "POST" });
      if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
      const blob = await resp.blob();
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `${manual?.title ?? "夹具说明书"}.docx`;
      a.click();
      URL.revokeObjectURL(url);
    } catch {
      setErrorMsg("导出失败，请稍后重试");
    } finally {
      setExportBusy(false);
      runningRef.current = false;
    }
  };

  const copyAll = async () => {
    if (!manual) return;
    const text = manual.chapters
      .filter((c) => c.content)
      .map((c) => `第${c.index}章 ${c.title}\n\n${c.content}`)
      .join("\n\n");
    try {
      await navigator.clipboard.writeText(text);
      setProgressText("已复制全文");
      setTimeout(() => setProgressText(""), 2000);
    } catch {
      setErrorMsg("复制失败，请检查浏览器剪贴板权限");
    }
  };

  if (!manual) {
    return <p className="py-10 text-center text-sm text-gray-400">加载中…</p>;
  }

  const active = manual.chapters.find((c) => c.id === activeChapter) ?? manual.chapters[0];
  const resumable = canResume(status, manual.outline.length > 0);
  const canGenerateOutline = status === "idle" || (status === "failed" && outline.length === 0);
  const showOutlineEditor = status === "waiting_user" || canGenerateOutline;

  // 运行架构图：自动触发当前功能对应的场景（2 大纲 / 3 撰写 / 4 导出）
  const autoScene = getHarnessScene({
    status,
    backendStatus: manual.status,
    outlineBusy,
    genBusy,
    optBusy,
    exporting: exportBusy,
    feedbackOpen,
  });

  const chapterNav = (
    <nav aria-label="章节导航" className="space-y-1">
      {manual.chapters.map((c) => (
        <button
          key={c.id}
          onClick={() => {
            setActiveChapter(c.id);
            setMobileNavOpen(false);
          }}
          className={`block w-full rounded-lg px-3 py-2 text-left text-sm hover:bg-gray-100 ${
            active?.id === c.id ? "bg-blue-50 font-medium text-primary" : "text-gray-700"
          }`}
        >
          第{c.index}章 {c.title}
          <span className="ml-2 text-xs text-gray-400">{c.status}</span>
        </button>
      ))}
    </nav>
  );

  return (
    <div>
      {/* 工具栏 */}
      <div className="mb-4 flex flex-wrap items-center gap-2">
        <StatusBadge status={status} />
        {status === "waiting_user" && (
          <button className="btn-primary" disabled={outlineBusy} onClick={generateOutline}>
            <ListTree size={15} aria-hidden />
            {outlineBusy ? "大纲生成中…" : "重新生成大纲"}
          </button>
        )}
        {canGenerateOutline && (
          <button className="btn-primary" disabled={outlineBusy} onClick={generateOutline}>
            <ListTree size={15} aria-hidden />
            {outlineBusy ? "大纲生成中…" : "生成大纲"}
          </button>
        )}
        {(status === "waiting_user" || resumable) && (
          <button
            className="btn-primary"
            disabled={genBusy || outline.length === 0}
            onClick={generateAll}
          >
            <Sparkles size={15} aria-hidden />
            {resumable ? "继续生成" : "确认大纲并生成全文"}
          </button>
        )}
        {status === "succeeded" && (
          <>
            <button className="btn-ghost" disabled={optBusy} onClick={optimizeAll}>
              <Wand2 size={15} aria-hidden />
              {optBusy ? "优化中…" : "一键全局优化"}
            </button>
            <button className="btn-ghost" onClick={copyAll}>
              <ClipboardCopy size={15} aria-hidden />
              复制全文
            </button>
            <button className="btn-primary" onClick={() => setFeedbackOpen(true)}>
              <Download size={15} aria-hidden />
              导出 .docx
            </button>
          </>
        )}
        {outlineDirty && status === "waiting_user" && (
          <button className="btn-plain" onClick={persistOutline}>
            保存大纲修改
          </button>
        )}
        <button
          className="btn-plain ml-auto min-h-0 py-1 lg:hidden"
          onClick={() => setMobileNavOpen((v) => !v)}
          aria-expanded={mobileNavOpen}
        >
          章节列表
        </button>
      </div>

      {progressText && (
        <p className="mb-3 flex items-center gap-2 rounded-lg bg-blue-50 px-3 py-2 text-sm text-blue-700">
          <span className="inline-block h-2 w-2 animate-pulse rounded-full bg-blue-500" aria-hidden />
          {progressText}
        </p>
      )}
      {errorMsg && (
        <p className="mb-3 flex items-center gap-2 rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700" role="alert">
          <XCircle size={15} aria-hidden />
          {errorMsg}
        </p>
      )}
      {status === "succeeded" && !errorMsg && (
        <p className="mb-3 flex items-center gap-2 rounded-lg bg-green-50 px-3 py-2 text-sm text-green-700">
          <CheckCircle2 size={15} aria-hidden />
          生成完成，共 {manual.chapters.length} 章。正文高亮句可悬停查看溯源。
        </p>
      )}

      <div className="flex gap-4">
        {/* 左：大纲区（待确认时编辑 / 其余时章节导航） */}
        <aside className="hidden w-72 flex-shrink-0 lg:block">
          <div className="card max-h-[75vh] overflow-auto p-3">
            {showOutlineEditor ? (
              <>
                <h2 className="mb-2 px-1 text-sm font-medium text-gray-700">大纲（可编辑）</h2>
                <OutlineTree outline={outline} onChange={saveOutline} disabled={running} />
              </>
            ) : (
              <>
                <h2 className="mb-2 px-1 text-sm font-medium text-gray-700">章节</h2>
                {chapterNav}
              </>
            )}
          </div>
        </aside>
        {mobileNavOpen && (
          <div className="card mb-3 max-h-64 w-full overflow-auto p-3 lg:hidden">
            {showOutlineEditor ? (
              <>
                <h2 className="mb-2 px-1 text-sm font-medium text-gray-700">大纲（可编辑）</h2>
                <OutlineTree outline={outline} onChange={saveOutline} disabled={running} />
              </>
            ) : (
              chapterNav
            )}
          </div>
        )}

        {/* 中：正文 */}
        <section className="min-w-0 flex-1">
          {active ? (
            <>
              <h1 className="mb-2 text-base font-semibold">
                第{active.index}章 {active.title}
              </h1>
              <ChapterView
                key={active.id}
                chapter={active}
                editable={!running}
                onSave={(content) => saveChapter(active.id, content)}
              />
              {active.audit_report && (active.audit_report.critical_count ?? 0) > 0 && (
                <details className="mt-3 rounded-lg border border-red-100 bg-red-50/50 p-3 text-xs">
                  <summary className="cursor-pointer font-medium text-red-700">
                    审计发现 {active.audit_report.critical_count} 个严重问题
                  </summary>
                  <ul className="mt-2 space-y-1">
                    {(active.audit_report.audit_details ?? [])
                      .filter((d) => d.severity === "CRITICAL")
                      .map((d, i) => (
                        <li key={i}>
                          [{d.type}] {d.error_segment} → {d.fix_suggestion}
                        </li>
                      ))}
                  </ul>
                </details>
              )}
            </>
          ) : (
            <div className="card p-10 text-center text-sm text-gray-400">
              {status === "idle" && "点击上方「生成大纲」开始"}
              {status === "waiting_user" && "左侧编辑大纲后，点击「确认大纲并生成全文」"}
              {running && progressText}
              {!["idle", "waiting_user", "running"].includes(status) && "暂无章节"}
            </div>
          )}

          {/* 运行架构图：始终显示在正文下方，随产品运行状态自动切换场景 */}
          <div className="mt-4">
            <HarnessArchitecture activeScene={autoScene} />
          </div>
        </section>

        {/* 右：对话面板预留（M3），本阶段隐藏 */}
      </div>

      <FeedbackModal open={feedbackOpen} docId={manualId} onClose={() => { setFeedbackOpen(false); void exportDocx(); }} />
      <OptimizeModal
        open={optimizeStats !== null}
        terminologyUnified={optimizeStats?.terminologyUnified ?? 0}
        formatFixed={optimizeStats?.formatFixed ?? 0}
        elapsedSeconds={optimizeStats?.elapsed ?? 0}
        onClose={() => setOptimizeStats(null)}
      />
    </div>
  );
}
