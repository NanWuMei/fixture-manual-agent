import type { BackendStatus } from "./types";

// 后端状态 → 前端统一状态（阶段2文档第三节）
export type UnifiedStatus =
  | "idle" // draft：未生成大纲
  | "submitting" // outline_generating
  | "waiting_user" // outline_ready：等待确认大纲
  | "running" // generating / optimizing（SSE 流中）
  | "succeeded" // completed
  | "failed" // failed（可续跑，已生成章节保留）
  | "disconnected"; // 服务重启/断连，需按 manual_id 查后端真实状态

export const STATUS_LABEL: Record<UnifiedStatus, string> = {
  idle: "待开始",
  submitting: "大纲生成中",
  waiting_user: "大纲待确认",
  running: "内容生成中",
  succeeded: "已完成",
  failed: "生成失败（可继续）",
  disconnected: "连接中断",
};

export const STATUS_TONE: Record<UnifiedStatus, "info" | "active" | "ok" | "bad" | "warn"> = {
  idle: "info",
  submitting: "active",
  waiting_user: "warn",
  running: "active",
  succeeded: "ok",
  failed: "bad",
  disconnected: "bad",
};

export function mapStatus(status: BackendStatus | string | null | undefined): UnifiedStatus {
  switch (status) {
    case "draft":
      return "idle";
    case "outline_generating":
      return "submitting";
    case "outline_ready":
      return "waiting_user";
    case "generating":
    case "optimizing":
      return "running";
    case "completed":
      return "succeeded";
    case "failed":
      return "failed";
    default:
      return "disconnected";
  }
}

/** 失败后允许"继续生成"：有 outline 且未全部完成的说明书可续跑。 */
export function canResume(status: UnifiedStatus, hasOutline: boolean): boolean {
  return status === "failed" && hasOutline;
}
