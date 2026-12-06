"use client";

import { useEffect, useState } from "react";
import { BadgeCheck, ShieldCheck, UserCog } from "lucide-react";
import { canSeeTeam, getSession, roleName } from "@/lib/auth";
import type { Role } from "@/lib/types";

interface Member {
  name: string;
  role: Role;
}

const ICONS: Record<Role, React.ReactNode> = {
  admin: <ShieldCheck size={16} aria-hidden />,
  teacher: <UserCog size={16} aria-hidden />,
  student: <BadgeCheck size={16} aria-hidden />,
};

export default function TeamPage() {
  const [members] = useState<Member[]>([
    { name: "王老师", role: "teacher" },
    { name: "李同学", role: "student" },
    { name: "张同学", role: "student" },
  ]);

  useEffect(() => {
    const session = getSession();
    if (!session) {
      window.location.href = "/login";
      return;
    }
    if (!canSeeTeam(session.role)) {
      window.location.href = "/dashboard"; // 学生角色不可见团队管理
    }
  }, []);

  return (
    <div className="mx-auto max-w-2xl">
      <h1 className="mb-4 text-lg font-semibold">团队与角色</h1>
      <p className="mb-4 text-sm text-gray-500">
        本阶段为角色演示数据；真实成员管理与邀请码鉴权第 3 阶段接通。
      </p>
      <div className="card divide-y">
        {members.map((m) => (
          <div key={m.name} className="flex items-center gap-3 px-4 py-3">
            <span className="text-gray-400">{ICONS[m.role]}</span>
            <span className="flex-1 text-sm">{m.name}</span>
            <span className="text-sm text-gray-500">{roleName(m.role)}</span>
          </div>
        ))}
      </div>
    </div>
  );
}
