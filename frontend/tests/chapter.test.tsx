import React from "react";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { ChapterView, splitContent } from "@/components/manual/ChapterView";
import type { Chapter } from "@/lib/types";

const chapter: Chapter = {
  id: 1,
  index: 1,
  title: "零件分析",
  content: "1 零件作用\n零件用于传递运动。\n1.1 结构形状\n零件由叉体和圆孔组成。",
  summary: "",
  suggested_words: 500,
  key_points: [],
  status: "done",
  source_map: [],
  source_refs: [],
  audit_report: null,
  error_msg: null,
};

describe("正文分节编辑", () => {
  it("按节和目拆分正文", () => {
    expect(splitContent(chapter.content)).toHaveLength(2);
  });

  it("修改指定小节后保存完整正文", async () => {
    const onSave = vi.fn().mockResolvedValue(true);
    render(<ChapterView chapter={chapter} editable onSave={onSave} />);

    fireEvent.click(screen.getByRole("button", { name: "编辑正文" }));
    fireEvent.change(screen.getByLabelText("1.1 结构形状"), {
      target: { value: "修改后的结构说明。" },
    });
    fireEvent.click(screen.getByRole("button", { name: "保存修改" }));

    await waitFor(() => expect(onSave).toHaveBeenCalled());
    expect(onSave.mock.calls[0][0]).toContain("1.1 结构形状\n修改后的结构说明。");
    expect(onSave.mock.calls[0][0]).toContain("零件用于传递运动。");
  });
});
