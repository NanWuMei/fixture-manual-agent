import { describe, expect, it } from "vitest";
import * as ops from "@/lib/outline";
import type { OutlineChapter } from "@/lib/types";

function sample(): OutlineChapter[] {
  return [
    {
      chapter_id: 1,
      title: "零件分析",
      suggested_words: 1000,
      key_points: [],
      data_source: "internal_rag",
      sections: [
        { title: "1 零件作用", subsections: ["1.1 结构", "1.2 材料"] },
        { title: "2 生产类型", subsections: ["2.1 纲领"] },
      ],
    },
    {
      chapter_id: 2,
      title: "夹具设计",
      suggested_words: 2000,
      key_points: [],
      data_source: "general_knowledge",
      sections: [],
    },
  ];
}

describe("大纲树操作（纯函数）", () => {
  it("改章名", () => {
    const next = ops.renameChapter(sample(), 0, "零件工艺分析");
    expect(next[0].title).toBe("零件工艺分析");
    expect(next[1].title).toBe("夹具设计");
  });

  it("换序并重编号", () => {
    const next = ops.moveChapter(sample(), 0, 1);
    expect(next[0].title).toBe("夹具设计");
    expect(next[0].chapter_id).toBe(1);
    expect(next[1].chapter_id).toBe(2);
  });

  it("越界换序为无操作", () => {
    const before = sample();
    expect(ops.moveChapter(before, 0, -1)).toBe(before);
    expect(ops.moveChapter(before, 1, 1)).toBe(before);
  });

  it("删章并重编号", () => {
    const next = ops.removeChapter(sample(), 0);
    expect(next).toHaveLength(1);
    expect(next[0].chapter_id).toBe(1);
  });

  it("节/目改名", () => {
    let o = ops.renameSection(sample(), 0, 0, "1 零件功用");
    o = ops.renameSubsection(o, 0, 0, 0, "1.1 结构形状");
    expect(o[0].sections?.[0].title).toBe("1 零件功用");
    expect(o[0].sections?.[0].subsections[0]).toBe("1.1 结构形状");
  });

  it("加节 / 加目 / 删目", () => {
    let o = ops.addSection(sample(), 1);
    expect(o[1].sections).toHaveLength(1);
    o = ops.addSubsection(o, 1, 0);
    expect(o[1].sections?.[0].subsections).toEqual(["新目"]);
    o = ops.removeSubsection(o, 1, 0, 0);
    expect(o[1].sections?.[0].subsections).toEqual([]);
  });

  it("兼容无 sections 字段的旧大纲（不抛错）", () => {
    const legacy = [{ ...sample()[1], sections: undefined }] as OutlineChapter[];
    expect(() => ops.addSection(legacy, 0)).not.toThrow();
    expect(ops.addSection(legacy, 0)[0].sections).toHaveLength(1);
  });
});
