import type { BackendStatus, ManualDetail, SseProgress } from "./types";

export type WorkflowStepState = "done" | "active" | "waiting" | "pending";

export interface WorkflowStep {
  id: "outline" | "chapters" | "optimize" | "export";
  label: string;
  tool: string;
  state: WorkflowStepState;
  detail: string;
}

export function getWorkflowSteps(
  status: BackendStatus,
  manual: ManualDetail,
  progress: Pick<SseProgress, "stage" | "chapter_index"> | null,
): WorkflowStep[] {
  const hasOutline = manual.outline.length > 0;
  const generatedCount = manual.chapters.filter((chapter) => chapter.content).length;
  const allGenerated = manual.chapters.length > 0 && generatedCount === manual.chapters.length;
  const optimizing = status === "optimizing" || progress?.stage === "optimizing";
  const generating = status === "generating" || progress?.stage === "generating" || progress?.stage === "auditing";

  return [
    {
      id: "outline",
      label: "规划大纲",
      tool: "outline_generate",
      state: status === "outline_generating" ? "active" : hasOutline ? (status === "outline_ready" ? "waiting" : "done") : "pending",
      detail: status === "outline_generating" ? "模型规划中" : hasOutline ? `${manual.outline.length} 个章节` : "等待需求",
    },
    {
      id: "chapters",
      label: "逐章生成",
      tool: "chapter_generate + rag_retrieve",
      state: generating ? "active" : allGenerated ? "done" : hasOutline ? "pending" : "pending",
      detail: generating && progress?.chapter_index
        ? `第 ${progress.chapter_index} 章 · ${progress.stage === "auditing" ? "纠错审计" : "RAG + 生成"}`
        : `${generatedCount}/${manual.chapters.length || manual.outline.length} 章`,
    },
    {
      id: "optimize",
      label: "全文优化",
      tool: "polish_full",
      state: optimizing ? "active" : status === "completed" ? "waiting" : "pending",
      detail: optimizing ? "术语与格式统一" : status === "completed" ? "可按需执行" : "等待正文",
    },
    {
      id: "export",
      label: "溯源导出",
      tool: "export_docx",
      state: status === "completed" ? "waiting" : "pending",
      detail: status === "completed" ? "可导出 .docx" : "等待全文",
    },
  ];
}
