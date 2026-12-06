"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { Plus } from "lucide-react";
import { StatusBadge } from "@/components/ui/StatusBadge";
import { api } from "@/lib/api";
import { getSession } from "@/lib/auth";
import { mapStatus } from "@/lib/status";
import type { ManualSummary } from "@/lib/types";

export default function DashboardPage() {
  const [manuals, setManuals] = useState<ManualSummary[] | null>(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);

  const load = useCallback(async () => {
    try {
      const data = await api<{ manuals: ManualSummary[] }>("/manuals");
      setManuals(data.manuals);
      setError("");
    } catch (err) {
      setError(err instanceof Error ? err.message : "加载失败");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    if (!getSession()) {
      // 未登录：硬跳转登录页（router.replace 在部分场景不生效，会卡在加载态）
      window.location.href = "/login";
      return;
    }
    load();
    const timer = setInterval(load, 10_000); // 列表轮询，感知状态变化
    return () => clearInterval(timer);
  }, [load]);

  if (typeof window !== "undefined" && !getSession()) {
    return <p className="py-10 text-center text-sm text-gray-400">正在跳转登录页…</p>;
  }

  return (
    <div>
      <div className="mb-4 flex items-center justify-between">
        <h1 className="text-lg font-semibold">我的说明书</h1>
        <Link
          href="/manuals/new"
          className="btn-primary"
          onClick={() => {
            // 埋点 1001：创建说明书_开始（fire-and-forget）
            void api("/events", { method: "POST", body: { event_id: 1001 } }).catch(() => {});
          }}
        >
          <Plus size={16} aria-hidden />
          创建新说明书
        </Link>
      </div>

      {/* 加载 / 空 / 失败 严格分离 */}
      {loading && <p className="py-10 text-center text-sm text-gray-400">加载中…</p>}
      {!loading && error && (
        <div className="card p-6 text-center">
          <p className="mb-3 text-sm text-red-600">{error}</p>
          <button className="btn-ghost" onClick={load}>
            重试
          </button>
        </div>
      )}
      {!loading && !error && manuals && manuals.length === 0 && (
        <div className="card p-10 text-center text-sm text-gray-500">
          还没有说明书，点击右上角「创建新说明书」开始
        </div>
      )}
      {!loading && !error && manuals && manuals.length > 0 && (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {manuals.map((m) => (
            <Link
              key={m.id}
              href={`/manuals/${m.id}`}
              className="card block p-4 transition-shadow hover:shadow-md"
            >
              <div className="mb-2 flex items-start justify-between gap-2">
                <h2 className="line-clamp-2 font-medium">{m.title}</h2>
                <StatusBadge status={mapStatus(m.status)} />
              </div>
              <p className="line-clamp-2 text-xs text-gray-500">{m.demand_text}</p>
              <p className="mt-3 text-xs text-gray-400">
                {m.chapter_count} 个章节 · {new Date(m.created_at).toLocaleString("zh-CN")}
              </p>
            </Link>
          ))}
        </div>
      )}
    </div>
  );
}
