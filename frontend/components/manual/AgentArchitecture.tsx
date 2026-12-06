"use client";

import { useState } from "react";
import {
  Activity,
  ArrowDown,
  ArrowRight,
  Bot,
  BrainCircuit,
  Check,
  ChevronDown,
  ChevronUp,
  Circle,
  Cloud,
  Cpu,
  Database,
  FileOutput,
  FileText,
  Layers3,
  LoaderCircle,
  LockKeyhole,
  Network,
  RefreshCw,
  ScanSearch,
  Server,
  ShieldCheck,
  Wrench,
} from "lucide-react";
import { getWorkflowSteps, type WorkflowStepState } from "@/lib/architecture";
import type { BackendStatus, ManualDetail, SseProgress } from "@/lib/types";

interface AgentArchitectureProps {
  status: BackendStatus;
  manual: ManualDetail;
  progress: Pick<SseProgress, "stage" | "chapter_index"> | null;
}

const stepStyle: Record<WorkflowStepState, string> = {
  done: "border-emerald-200 bg-emerald-50/70 text-emerald-800",
  active: "border-blue-300 bg-blue-50 text-blue-800 shadow-sm shadow-blue-100",
  waiting: "border-amber-200 bg-amber-50/70 text-amber-800",
  pending: "border-gray-200 bg-gray-50/70 text-gray-500",
};

const layers = [
  {
    name: "交互层",
    tech: "Next.js",
    icon: FileText,
    color: "bg-sky-50 text-sky-700 border-sky-100",
    items: ["需求输入", "大纲树编辑", "进度反馈", "溯源高亮", "DOCX 下载"],
  },
  {
    name: "产品层",
    tech: "FastAPI",
    icon: Server,
    color: "bg-indigo-50 text-indigo-700 border-indigo-100",
    items: ["Token 鉴权", "说明书 / 知识库路由", "SSE 进度", "埋点采集"],
  },
  {
    name: "Agent 编排层",
    tech: "单 Agent · 串行工作流",
    icon: Bot,
    color: "bg-violet-50 text-violet-700 border-violet-100",
    items: ["Agent Loop", "工具分发", "任务状态", "上下文记忆", "权限检查"],
  },
  {
    name: "模型层",
    tech: "生成与向量化解耦",
    icon: Cpu,
    color: "bg-fuchsia-50 text-fuchsia-700 border-fuchsia-100",
    items: ["deepseek-v4.1-flash", "qwen3.7-text-embedding-flash"],
  },
  {
    name: "能力集成层",
    tech: "原子工具",
    icon: Wrench,
    color: "bg-amber-50 text-amber-700 border-amber-100",
    items: ["Chroma RAG 检索", "PDF / Word 解析", "全文纠错", ".docx 生成"],
  },
  {
    name: "数据层",
    tech: "本地持久化",
    icon: Database,
    color: "bg-emerald-50 text-emerald-700 border-emerald-100",
    items: ["SQLite 任务与反馈", "Chroma 向量", "uploads 文件", "日志与轨迹"],
  },
  {
    name: "基础设施层",
    tech: "单实例",
    icon: Cloud,
    color: "bg-slate-100 text-slate-700 border-slate-200",
    items: ["veFaaS 部署", "前后端分离", "环境变量注入"],
  },
];

const tools = [
  ["document_ingest", "解析分块并写入知识库"],
  ["rag_retrieve", "返回 Top-k 片段、来源与页码"],
  ["outline_generate", "生成结构化章节大纲"],
  ["chapter_generate", "检索、撰写并沉淀章节摘要"],
  ["polish_full", "统一全文术语与格式"],
  ["export_docx", "保留标题层级与溯源批注"],
];

function StepIcon({ state }: { state: WorkflowStepState }) {
  if (state === "done") return <Check size={13} aria-hidden />;
  if (state === "active") return <LoaderCircle size={13} className="animate-spin" aria-hidden />;
  return <Circle size={11} aria-hidden />;
}

export function AgentArchitecture({ status, manual, progress }: AgentArchitectureProps) {
  const [expanded, setExpanded] = useState(true);
  const steps = getWorkflowSteps(status, manual, progress);
  const sourceCount = manual.chapters.reduce((total, chapter) => total + chapter.source_refs.length, 0);
  const summaryCount = manual.chapters.filter((chapter) => chapter.summary).length;
  const auditCount = manual.chapters.filter((chapter) => chapter.audit_report).length;
  const activeStep = steps.find((step) => step.state === "active");

  return (
    <section className="card mb-4 overflow-hidden" aria-label="Agent 运行架构">
      <div className="flex flex-wrap items-center gap-3 border-b border-gray-100 px-4 py-3">
        <div className="flex items-center gap-2">
          <span className="rounded-lg bg-slate-900 p-1.5 text-white">
            <Network size={16} aria-hidden />
          </span>
          <div>
            <h2 className="text-sm font-semibold text-gray-800">Agent 运行架构</h2>
            <p className="text-[11px] text-gray-400">单 Agent · 串行编排 · 状态可恢复</p>
          </div>
        </div>
        <div className="flex min-w-0 flex-1 flex-wrap items-center gap-1.5 text-[11px]">
          <span className="rounded-md border border-blue-100 bg-blue-50 px-2 py-1 font-mono text-blue-700">
            deepseek-v4.1-flash
          </span>
          <span className="rounded-md border border-violet-100 bg-violet-50 px-2 py-1 font-mono text-violet-700">
            qwen3.7-text-embedding-flash
          </span>
        </div>
        <button
          type="button"
          className="btn-plain ml-auto min-h-0 px-2.5 py-1.5 text-xs"
          onClick={() => setExpanded((value) => !value)}
          aria-expanded={expanded}
          aria-controls="agent-architecture-details"
        >
          {expanded ? <ChevronUp size={14} aria-hidden /> : <ChevronDown size={14} aria-hidden />}
          {expanded ? "收起架构" : "展开七层架构"}
        </button>
      </div>

      <div className="grid gap-2 p-3 sm:grid-cols-2 xl:grid-cols-4">
        {steps.map((step, index) => (
          <div key={step.id} className="relative min-w-0">
            <div className={`h-full rounded-lg border p-3 ${stepStyle[step.state]}`}>
              <div className="mb-1.5 flex items-center gap-1.5 text-xs font-medium">
                <StepIcon state={step.state} />
                <span>{String(index + 1).padStart(2, "0")} · {step.label}</span>
              </div>
              <p className="truncate font-mono text-[10px] opacity-70" title={step.tool}>{step.tool}</p>
              <p className="mt-1.5 truncate text-[11px]" title={step.detail}>{step.detail}</p>
            </div>
            {index < steps.length - 1 && (
              <ArrowRight className="absolute -right-2.5 top-1/2 z-10 hidden -translate-y-1/2 text-gray-300 xl:block" size={14} aria-hidden />
            )}
          </div>
        ))}
      </div>

      <div className="flex flex-wrap items-center gap-x-4 gap-y-1 border-t border-gray-100 bg-gray-50/60 px-4 py-2 text-[11px] text-gray-500">
        <span className="flex items-center gap-1">
          <Activity size={12} aria-hidden />
          {activeStep ? `当前：${activeStep.label}` : "工作流已就绪"}
        </span>
        <span>任务状态持久化</span>
        <span>失败可从大纲续跑</span>
        <span>关键事实锁死 · 引用可溯源</span>
      </div>

      {expanded && (
        <div id="agent-architecture-details" className="border-t border-gray-100 p-4">
          <div className="mb-4 rounded-xl border border-slate-200 bg-slate-950 px-4 py-3 text-center">
            <p className="text-[10px] font-medium uppercase tracking-[0.2em] text-slate-500">END-TO-END DATA FLOW</p>
            <p className="mt-1 text-sm font-medium text-white">用户输入 <span className="mx-2 text-blue-400">→</span> Agent 编排 <span className="mx-2 text-blue-400">→</span> RAG + 双模型 <span className="mx-2 text-blue-400">→</span> 数据持久化 <span className="mx-2 text-blue-400">→</span> DOCX</p>
          </div>
          <div className="space-y-3">
            {layers.map((layer, index) => {
              const Icon = layer.icon;
              return (
                <article key={layer.name} className={`relative rounded-xl border p-4 md:flex md:items-center md:gap-5 ${layer.color}`}>
                  <div className="mb-3 flex items-center gap-2 md:mb-0 md:w-52 md:flex-shrink-0">
                    <span className="rounded-lg bg-white/80 p-2 shadow-sm"><Icon size={18} aria-hidden /></span>
                    <div>
                      <h3 className="text-sm font-semibold">{String(index + 1).padStart(2, "0")} {layer.name}</h3>
                      <span className="text-[11px] opacity-60">{layer.tech}</span>
                    </div>
                  </div>
                  <div className="flex flex-1 flex-wrap gap-2">
                    {layer.items.map((item) => (
                      <span key={item} className="rounded-md border border-current/10 bg-white/80 px-2.5 py-1.5 text-xs shadow-sm">
                        {item}
                      </span>
                    ))}
                  </div>
                  {index < layers.length - 1 && (
                    <span className="absolute -bottom-3 left-8 z-10 rounded-full border border-gray-200 bg-white p-0.5 text-gray-400">
                      <ArrowDown size={13} aria-hidden />
                    </span>
                  )}
                </article>
              );
            })}
          </div>

          <div className="mt-4 grid gap-3 lg:grid-cols-3">
            <section className="rounded-lg border border-gray-200 p-3 lg:col-span-2">
              <h3 className="mb-3 flex items-center gap-1.5 text-xs font-semibold text-gray-700">
                <Wrench size={14} aria-hidden /> 工具分发
              </h3>
              <div className="grid gap-2 sm:grid-cols-2">
                {tools.map(([name, description]) => (
                  <div key={name} className="rounded-md bg-gray-50 px-2.5 py-2">
                    <code className="text-[11px] font-medium text-gray-700">{name}</code>
                    <p className="mt-0.5 text-[10px] text-gray-400">{description}</p>
                  </div>
                ))}
              </div>
            </section>

            <section className="rounded-lg border border-gray-200 p-3">
              <h3 className="mb-3 flex items-center gap-1.5 text-xs font-semibold text-gray-700">
                <BrainCircuit size={14} aria-hidden /> 上下文与记忆
              </h3>
              <dl className="grid grid-cols-2 gap-2 text-center">
                <div className="rounded-md bg-violet-50 p-2">
                  <dt className="text-[10px] text-violet-500">事实库字段</dt>
                  <dd className="text-lg font-semibold text-violet-700">{Object.keys(manual.truth_base).length}</dd>
                </div>
                <div className="rounded-md bg-blue-50 p-2">
                  <dt className="text-[10px] text-blue-500">全局术语</dt>
                  <dd className="text-lg font-semibold text-blue-700">{manual.terminology.length}</dd>
                </div>
                <div className="rounded-md bg-emerald-50 p-2">
                  <dt className="text-[10px] text-emerald-500">章节摘要</dt>
                  <dd className="text-lg font-semibold text-emerald-700">{summaryCount}</dd>
                </div>
                <div className="rounded-md bg-amber-50 p-2">
                  <dt className="text-[10px] text-amber-500">溯源引用</dt>
                  <dd className="text-lg font-semibold text-amber-700">{sourceCount}</dd>
                </div>
              </dl>
              <p className="mt-2 text-[10px] leading-relaxed text-gray-400">
                doc_config / structure / truth_base / writing_memory 随任务读写；跨章节传递摘要与术语。
              </p>
            </section>
          </div>

          <div className="mt-3 grid gap-2 sm:grid-cols-2 lg:grid-cols-4">
            <div className="rounded-lg border border-gray-200 p-3">
              <RefreshCw size={15} className="mb-2 text-blue-600" aria-hidden />
              <h3 className="text-xs font-medium">Agent Loop</h3>
              <p className="mt-1 text-[11px] leading-relaxed text-gray-500">需求 → 模型 → 工具 → 结果回填，逐章循环直至完成。</p>
            </div>
            <div className="rounded-lg border border-gray-200 p-3">
              <ScanSearch size={15} className="mb-2 text-emerald-600" aria-hidden />
              <h3 className="text-xs font-medium">检索与审计</h3>
              <p className="mt-1 text-[11px] leading-relaxed text-gray-500">RAG 未命中不编造数值；已记录 {auditCount} 份章节审计报告。</p>
            </div>
            <div className="rounded-lg border border-gray-200 p-3">
              <ShieldCheck size={15} className="mb-2 text-violet-600" aria-hidden />
              <h3 className="text-xs font-medium">安全与降级</h3>
              <p className="mt-1 text-[11px] leading-relaxed text-gray-500">Token 鉴权、删除保护；低召回转模糊检索，失败最多重试 3 次。</p>
            </div>
            <div className="rounded-lg border border-gray-200 p-3">
              <Layers3 size={15} className="mb-2 text-amber-600" aria-hidden />
              <h3 className="text-xs font-medium">可观测性</h3>
              <p className="mt-1 text-[11px] leading-relaxed text-gray-500">SSE 进度、结构化日志、生成耗时、采纳反馈与全链路轨迹。</p>
            </div>
          </div>

          <div className="mt-3 flex flex-wrap items-center gap-2 rounded-lg bg-slate-900 px-3 py-2.5 text-[11px] text-slate-300">
            <LockKeyhole size={13} className="text-emerald-400" aria-hidden />
            <span className="font-medium text-white">运行边界</span>
            <span>1–2 人使用</span><span className="text-slate-600">/</span>
            <span>同步串行</span><span className="text-slate-600">/</span>
            <span>无子 Agent</span><span className="text-slate-600">/</span>
            <span>无 MCP</span><span className="text-slate-600">/</span>
            <span>确定性状态机收尾</span>
            <FileOutput size={13} className="ml-auto text-slate-400" aria-hidden />
          </div>
          <p className="mt-2 text-[10px] text-gray-400">阶段高亮来自说明书状态与 SSE 事件；具体工具时序以后端日志为准。</p>
        </div>
      )}
    </section>
  );
}
