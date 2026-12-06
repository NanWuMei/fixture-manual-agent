import { describe, expect, it } from "vitest";
import { getWorkflowSteps } from "@/lib/architecture";
import type { ManualDetail } from "@/lib/types";

const manual: ManualDetail = {
  id: 1,
  title: "测试说明书",
  status: "draft",
  demand_text: "测试需求",
  error_msg: null,
  chapter_count: 2,
  created_at: "2026-01-01T00:00:00Z",
  doc_config: {},
  outline: [],
  truth_base: {},
  terminology: [],
  chapters: [
    {
      id: 1,
      index: 1,
      title: "第一章",
      content: "",
      summary: "",
      suggested_words: 500,
      key_points: [],
      status: "pending",
      source_map: [],
      source_refs: [],
      audit_report: null,
      error_msg: null,
    },
    {
      id: 2,
      index: 2,
      title: "第二章",
      content: "正文",
      summary: "摘要",
      suggested_words: 500,
      key_points: [],
      status: "done",
      source_map: [],
      source_refs: [],
      audit_report: null,
      error_msg: null,
    },
  ],
};

describe("Agent 工作流展示状态", () => {
  it("大纲生成时高亮规划步骤", () => {
    const steps = getWorkflowSteps("outline_generating", manual, null);
    expect(steps[0].state).toBe("active");
    expect(steps.slice(1).every((step) => step.state === "pending")).toBe(true);
  });

  it("大纲就绪后等待用户确认", () => {
    const outlined = { ...manual, status: "outline_ready" as const, outline: [
      { chapter_id: 1, title: "第一章", suggested_words: 500, key_points: [], data_source: "" },
    ] };
    const steps = getWorkflowSteps("outline_ready", outlined, null);
    expect(steps[0].state).toBe("waiting");
    expect(steps[0].detail).toBe("1 个章节");
  });

  it("SSE 审计事件驱动逐章步骤和真实章节进度", () => {
    const steps = getWorkflowSteps("generating", manual, {
      stage: "auditing",
      chapter_index: 1,
    });
    expect(steps[1].state).toBe("active");
    expect(steps[1].detail).toBe("第 1 章 · 纠错审计");
    expect(steps[1].tool).toContain("rag_retrieve");
  });

  it("优化中只高亮全文优化步骤", () => {
    const generated = {
      ...manual,
      chapters: manual.chapters.map((chapter) => ({ ...chapter, content: "正文" })),
    };
    const steps = getWorkflowSteps("optimizing", generated, null);
    expect(steps[1].state).toBe("done");
    expect(steps[2].state).toBe("active");
  });

  it("完成后开放优化和导出，不伪造导出中状态", () => {
    const completed = { ...manual, status: "completed" as const };
    const steps = getWorkflowSteps("completed", completed, null);
    expect(steps[2].state).toBe("waiting");
    expect(steps[3].state).toBe("waiting");
    expect(steps[3].detail).toBe("可导出 .docx");
  });
});
