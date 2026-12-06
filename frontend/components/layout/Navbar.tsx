"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { FileText, LogOut, Users } from "lucide-react";
import { canSeeTeam, getSession, roleName, signOut, type Session } from "@/lib/auth";

const NAV = [
  { href: "/dashboard", label: "说明书" },
  { href: "/manuals/new", label: "新建" },
];

export function Navbar() {
  const pathname = usePathname();
  const router = useRouter();
  const [session, setSession] = useState<Session | null>(null);

  useEffect(() => {
    setSession(getSession());
  }, [pathname]);

  const isLogin = pathname === "/login";
  if (isLogin) return null;

  return (
    <header className="sticky top-0 z-20 border-b border-gray-200 bg-white">
      <div className="mx-auto flex h-14 w-full max-w-7xl items-center gap-4 px-4">
        <Link href="/dashboard" className="flex items-center gap-2 font-semibold text-primary">
          <FileText size={20} aria-hidden />
          <span className="hidden sm:inline">夹具说明书</span>
        </Link>
        <nav className="hidden items-center gap-1 sm:flex" aria-label="主导航">
          {NAV.map((item) => (
            <Link
              key={item.href}
              href={item.href}
              className={`rounded-lg px-3 py-2 text-sm hover:bg-gray-100 ${
                pathname.startsWith(item.href) ? "font-medium text-primary" : "text-gray-600"
              }`}
            >
              {item.label}
            </Link>
          ))}
          {canSeeTeam(session?.role) && (
            <Link
              href="/team"
              className={`flex items-center gap-1 rounded-lg px-3 py-2 text-sm hover:bg-gray-100 ${
                pathname.startsWith("/team") ? "font-medium text-primary" : "text-gray-600"
              }`}
            >
              <Users size={15} aria-hidden />
              团队
            </Link>
          )}
        </nav>
        <div className="ml-auto flex items-center gap-2 text-sm text-gray-500">
          {session ? (
            <>
              <span className="hidden sm:inline">
                {session.username}（{roleName(session.role)}）
              </span>
              <span className="sm:hidden">{roleName(session.role)}</span>
              <button
                className="flex items-center gap-1 rounded-lg px-2 py-1 hover:bg-gray-100"
                onClick={() => {
                  signOut();
                  router.push("/login");
                }}
              >
                <LogOut size={15} aria-hidden />
                <span className="hidden sm:inline">退出</span>
              </button>
            </>
          ) : (
            <Link href="/login" className="text-primary hover:underline">
              登录
            </Link>
          )}
        </div>
      </div>
    </header>
  );
}
