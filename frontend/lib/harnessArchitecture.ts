import type { BackendStatus } from "./types";
import type { UnifiedStatus } from "./status";

/* 运行架构图数据：与「运行架构.html」一致的四步主线 + Agent Loop 主干 + 权限闸门 + 工具池 + 任务链 */

export interface HarnessTool {
  id: string; // 工具 id（data-tool）
  name: string; // 英文名
  cn: string; // 中文名
  desc: string;
  reuse?: string; // 复用标注，如 "复用 ×2"
  cols: number[]; // 静态参与的步骤（1-4），整体视图下的列填充
}

export interface HarnessScene {
  key: number; // 1-4
  title: string; // 四步主线名称
  tools: string[]; // 该场景命中的工具
  hitGate: number; // 命中的权限闸门序号，0 = 全部放行
  gateResult: string; // 闸门结果文案（含 <b> 高亮）
  ok: boolean;
  tasks: string[]; // 命中的任务工具
  note: string; // 场景说明
}

export const HARNESS_STEPS = [
  { key: 1, title: "新建说明书", desc: "上传文档 + 用户基本需求" },
  { key: 2, title: "生成大纲", desc: "知识检索 · 大纲生成 · 大纲确认" },
  { key: 3, title: "正文撰写", desc: "分章撰写 · 溯源核对 · 全文优化" },
  { key: 4, title: "导出下载", desc: "终检 · 溯源附录 · Word/PDF" },
] as const;

export const HARNESS_GATES = [
  { id: 1, name: "闸门 1 · 拒绝列表", desc: "删库 / 覆盖原文件 → 硬拦截" },
  { id: 2, name: "闸门 2 · 规则匹配", desc: "批量写库、导出到本地 → 转审批" },
  { id: 3, name: "闸门 3 · 用户审批", desc: "allow / deny，结果回 tool_result" },
] as const;

export const HARNESS_TOOLS: HarnessTool[] = [
  { id: "file_parse", name: "file_parse", cn: "文档解析", desc: "PDF / Word / 图片 → 纯文本", cols: [1] },
  { id: "chunk_index", name: "chunk_index", cn: "切块入库", desc: "切片 + 页码来源，写入向量库", cols: [1] },
  { id: "requirement_parse", name: "requirement_parse", cn: "需求解析", desc: "用户诉求 → 写作规格（体裁/范围/交付）", reuse: "复用 ×2", cols: [1, 2] },
  { id: "rag_retrieve", name: "rag_retrieve", cn: "知识检索", desc: "提问 → Top-k 片段 + 出处", reuse: "复用 ×2", cols: [2, 3] },
  { id: "term_normalize", name: "term_normalize", cn: "术语统一", desc: "型号 / 参数 / 叫法对齐术语表", reuse: "复用 ×2", cols: [2, 3] },
  { id: "generate", name: "generate", cn: "生成", desc: "mode = outline / chapter / polish，一个工具管三步写作", reuse: "复用 ×2", cols: [2, 3] },
  { id: "outline_confirm", name: "outline_confirm", cn: "大纲确认", desc: "等待前端确认，改节点 / 加删章节", cols: [2] },
  { id: "trace_bind", name: "trace_bind", cn: "溯源绑定", desc: "每段挂来源锚点（文件/页码/片段）", reuse: "复用 ×2", cols: [3, 4] },
  { id: "check_verify", name: "check_verify", cn: "核对校验", desc: "scope = chapter / full：事实、溯源、一致性", reuse: "复用 ×2", cols: [3, 4] },
  { id: "export_docx", name: "export_docx", cn: "导出文件", desc: "Word / PDF + 溯源附录打包下载", cols: [4] },
];

export const HARNESS_TASKS = [
  { id: 1, tid: "T1", title: "新建说明书", meta: "无依赖 · file_parse + chunk_index" },
  { id: 2, tid: "T2", title: "生成大纲", meta: "blockedBy T1 · 大纲没确认不放行" },
  { id: 3, tid: "T3", title: "正文撰写", meta: "blockedBy T2 · 按章节循环生成" },
  { id: 4, tid: "T4", title: "导出下载", meta: "blockedBy T3 · 终检通过才给文件" },
] as const;

export const HARNESS_TASK_TOOLS = [
  { id: "create_task", name: "create_task", desc: "建任务给 ID" },
  { id: "update_task", name: "update_task", desc: "改状态 · 写依赖" },
  { id: "list_tasks", name: "list_tasks", desc: "一行摘要看全局" },
  { id: "get_task", name: "get_task", desc: "读任务全部内容" },
  { id: "claim_task", name: "claim_task", desc: "依赖未完成不可领" },
  { id: "complete_task", name: "complete_task", desc: "完成并解锁下游" },
] as const;

export const HARNESS_SCENES: HarnessScene[] = [
  {
    key: 1,
    title: "新建说明书",
    tools: ["file_parse", "chunk_index", "requirement_parse"],
    hitGate: 2,
    gateResult: "闸门 2 命中：外部文档批量入库 → <b>弹窗确认后执行</b>",
    ok: false,
    tasks: ["create_task", "claim_task"],
    note: "T1 正在被做：create_task 建出 4 个任务，claim_task 认领 T1；T2~T4 还在等。",
  },
  {
    key: 2,
    title: "生成大纲",
    tools: ["requirement_parse", "rag_retrieve", "term_normalize", "generate", "outline_confirm"],
    hitGate: 0,
    gateResult: "三道闸门全过：<b>只读检索 + 生成，直接放行</b>",
    ok: true,
    tasks: ["claim_task", "complete_task"],
    note: "complete_task 把 T1 标完成并解锁 T2，claim_task 认领 T2；大纲没被前端确认前，T3 一直被 blockedBy 挡着。",
  },
  {
    key: 3,
    title: "正文撰写",
    tools: ["rag_retrieve", "term_normalize", "generate", "trace_bind", "check_verify"],
    hitGate: 0,
    gateResult: "三道闸门全过：<b>草稿写入工作区白名单路径</b>",
    ok: true,
    tasks: ["claim_task", "complete_task"],
    note: "complete_task 完成 T2、claim_task 认领 T3；每写完一章 update_task 记一次进度，断线可接着写。",
  },
  {
    key: 4,
    title: "导出下载",
    tools: ["trace_bind", "check_verify", "export_docx"],
    hitGate: 2,
    gateResult: "闸门 2 命中：文件导出到本地 → <b>用户点下载即确认</b>",
    ok: false,
    tasks: ["claim_task", "complete_task"],
    note: "完成 T3、认领 T4；终检通过后 export_docx 出文件，complete_task 收尾，整条任务链关闭。",
  },
];

/* 产品运行状态 → 自动触发的场景（返回 1-4，null = 不自动切换） */
export interface HarnessSceneInput {
  status: UnifiedStatus;
  backendStatus: BackendStatus | string | null | undefined;
  outlineBusy: boolean;
  genBusy: boolean;
  optBusy: boolean;
  exporting: boolean;
  feedbackOpen: boolean;
}

export function getHarnessScene(input: HarnessSceneInput): number | null {
  // 导出（含导出前的采纳反馈弹窗）→ 4
  if (input.feedbackOpen || input.exporting) return 4;
  // 全文优化 → 并入正文撰写 3
  if (input.optBusy || input.backendStatus === "optimizing") return 3;
  // 正文生成 → 3
  if (input.genBusy || input.backendStatus === "generating" || input.status === "running") return 3;
  // 大纲生成 → 2
  if (input.outlineBusy || input.backendStatus === "outline_generating") return 2;
  if (input.status === "waiting_user") return 2;
  return null;
}
