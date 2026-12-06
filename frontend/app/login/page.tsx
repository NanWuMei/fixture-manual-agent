"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { api } from "@/lib/api";
import { signIn } from "@/lib/auth";
import type { Role } from "@/lib/types";

interface LoginResp {
  token: string;
  username: string;
  role: Role;
}

export default function LoginPage() {
  const router = useRouter();
  const [invite, setInvite] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!invite.trim()) {
      setError("请输入邀请码");
      return;
    }
    setLoading(true);
    setError("");
    try {
      const resp = await api<LoginResp>("/auth/login", {
        method: "POST",
        body: { invite_code: invite.trim() },
      });
      signIn(resp.token, resp.role, resp.username);
      router.push("/dashboard");
    } catch (err) {
      setError(err instanceof Error ? err.message : "登录失败，请稍后重试");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="mx-auto flex max-w-sm flex-col items-center pt-16">
      <h1 className="mb-1 text-xl font-semibold">欢迎使用夹具说明书生成</h1>
      <p className="mb-6 text-sm text-gray-500">输入邀请码开始使用</p>
      <form onSubmit={submit} className="card w-full space-y-4 p-6">
        <div>
          <label className="label" htmlFor="invite">
            邀请码
          </label>
          <input
            id="invite"
            className="input"
            placeholder="请输入邀请码"
            value={invite}
            onChange={(e) => setInvite(e.target.value)}
            autoComplete="off"
          />
        </div>
        {error && (
          <p className="text-sm text-red-600" role="alert">
            {error}
          </p>
        )}
        <button type="submit" className="btn-primary w-full" disabled={loading}>
          {loading ? "登录中…" : "进入系统"}
        </button>
      </form>
    </div>
  );
}
