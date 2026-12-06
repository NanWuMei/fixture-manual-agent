import { describe, expect, it } from "vitest";
import { canResume, mapStatus, STATUS_LABEL } from "@/lib/status";

describe("状态映射（后端 → 前端统一状态）", () => {
  it("覆盖全部合法后端状态", () => {
    expect(mapStatus("draft")).toBe("idle");
    expect(mapStatus("outline_generating")).toBe("submitting");
    expect(mapStatus("outline_ready")).toBe("waiting_user");
    expect(mapStatus("generating")).toBe("running");
    expect(mapStatus("optimizing")).toBe("running");
    expect(mapStatus("completed")).toBe("succeeded");
    expect(mapStatus("failed")).toBe("failed");
  });

  it("未知/空状态映射为 disconnected", () => {
    expect(mapStatus(undefined)).toBe("disconnected");
    expect(mapStatus("")).toBe("disconnected");
    expect(mapStatus("weird")).toBe("disconnected");
  });

  it("每个统一状态都有展示文案", () => {
    for (const s of ["idle", "submitting", "waiting_user", "running", "succeeded", "failed", "disconnected"]) {
      expect(STATUS_LABEL[s as keyof typeof STATUS_LABEL]).toBeTruthy();
    }
  });

  it("失败且有大纲时可续跑（已生成章节保留）", () => {
    expect(canResume("failed", true)).toBe(true);
    expect(canResume("failed", false)).toBe(false);
    expect(canResume("succeeded", true)).toBe(false);
  });
});
