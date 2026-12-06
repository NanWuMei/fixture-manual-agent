"use client";

import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { HarnessArchitecture } from "@/components/manual/HarnessArchitecture";
import { api, AppError } from "@/lib/api";
import { getSession } from "@/lib/auth";
import type { DocumentItem } from "@/lib/types";

export default function NewManualPage() {
  const router = useRouter();
  const [demand, setDemand] = useState("拨叉831003 钻Φ22花键底孔工序的专用夹具说明书");
  const [targetWords, setTargetWords] = useState(6000);
  const [docs, setDocs] = useState<DocumentItem[] | null>(null);
  const [selected, setSelected] = useState<Set<number>>(new Set());
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!getSession()) {
      window.location.href = "/login";
      return;
    }
    api<{ documents: DocumentItem[] }>("/documents")
      .then((d) => setDocs(d.documents.filter((x) => x.status === "parsed")))
      .catch((e) => setError(e instanceof AppError ? e.userMessage : "文档列表加载失败"));
  }, []);

  const toggle = (id: number) => {
    setSelected((prev) => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  };

  const submit = async () => {
    if (!demand.trim() || submitting) return;
    setSubmitting(true);
    setError("");
    try {
      const m = await api<{ id: number }>("/manuals", {
        method: "POST",
        body: {
          demand_text: demand.trim(),
          target_words: targetWords,
          document_ids: [...selected],
        },
      });
      router.push(`/manuals/${m.id}`);
    } catch (e) {
      setError(e instanceof AppError ? e.userMessage : "创建失败，请重试");
      setSubmitting(false);
    }
  };

  return (
    <div>
      <div className="mx-auto max-w-2xl">
        <h1 className="mb-4 text-lg font-semibold">创建新说明书</h1>

      <section className="card p-5">
        <h2 className="mb-3 text-sm font-medium text-gray-700">第 1 步 · 描述需求</h2>
        <label className="label" htmlFor="demand">
          请用一句话描述您要生成的说明书（零件名称、工序名称、技术要求等）
        </label>
        <textarea
          id="demand"
          className="input min-h-[96px]"
          placeholder="例如：拨叉831003 钻Φ22花键底孔工序的专用夹具说明书"
          value={demand}
          onChange={(e) => setDemand(e.target.value)}
        />
        <div className="mt-3">
          <label className="label" htmlFor="words">
            目标总字数
          </label>
          <input
            id="words"
            type="number"
            className="input"
            min={2000}
            step={1000}
            value={targetWords}
            onChange={(e) => setTargetWords(Number(e.target.value) || 6000)}
          />
        </div>
      </section>

      <section className="card mt-4 p-5">
        <h2 className="mb-3 text-sm font-medium text-gray-700">
          第 2 步 · 关联参考文档（勾选作为核心参考）
        </h2>
        {docs === null && <p className="text-sm text-gray-400">文档加载中…</p>}
        {docs && docs.length === 0 && (
          <p className="text-sm text-gray-500">知识库暂无可用文档，可直接创建（系统将使用预置教材）</p>
        )}
        {docs && docs.length > 0 && (
          <ul className="max-h-64 space-y-1 overflow-auto">
            {docs.map((d) => (
              <li key={d.id}>
                <label className="flex cursor-pointer items-center gap-2 rounded-lg px-2 py-2 text-sm hover:bg-gray-50">
                  <input
                    type="checkbox"
                    className="h-4 w-4"
                    checked={selected.has(d.id)}
                    onChange={() => toggle(d.id)}
                  />
                  <span className="flex-1">{d.filename}</span>
                  {d.is_preset && (
                    <span className="rounded bg-green-50 px-1.5 text-xs text-green-600">预置</span>
                  )}
                </label>
              </li>
            ))}
          </ul>
        )}
      </section>

      {error && (
        <p className="mt-3 text-sm text-red-600" role="alert">
          {error}
        </p>
      )}
      <div className="mt-5 flex justify-end gap-2">
        <button className="btn-plain" onClick={() => router.back()}>
          取消
        </button>
        <button className="btn-primary" disabled={!demand.trim() || submitting} onClick={submit}>
          {submitting ? "创建中…" : "创建并进入"}
        </button>
      </div>
      </div>

      {/* 运行架构图：新建场景默认亮起，可点四步切换 */}
      <div className="mx-auto mt-6 max-w-5xl">
        <HarnessArchitecture activeScene={1} />
      </div>
    </div>
  );
}
