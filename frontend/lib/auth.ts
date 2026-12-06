import type { Role } from "./types";

const KEY_TOKEN = "session_token";
const KEY_ROLE = "role";
const KEY_USER = "username";

export interface Session {
  token: string;
  role: Role;
  username: string;
}

const ROLE_NAMES: Record<Role, string> = {
  student: "学生",
  teacher: "指导教师",
  admin: "超级管理员",
};

export function roleName(role: Role): string {
  return ROLE_NAMES[role];
}

/** 登录态：后端 /auth/login 换发的签名 token（本地仅存 token，鉴权以后端为准）。 */
export function getSession(): Session | null {
  if (typeof window === "undefined") return null;
  const token = window.localStorage.getItem(KEY_TOKEN);
  const role = window.localStorage.getItem(KEY_ROLE) as Role | null;
  const username = window.localStorage.getItem(KEY_USER) ?? "";
  if (!token || !role) return null;
  return { token, role, username };
}

export function signIn(token: string, role: Role, username: string): Session {
  window.localStorage.setItem(KEY_TOKEN, token);
  window.localStorage.setItem(KEY_ROLE, role);
  window.localStorage.setItem(KEY_USER, username);
  return { token, role, username };
}

export function signOut(): void {
  if (typeof window === "undefined") return;
  window.localStorage.removeItem(KEY_TOKEN);
  window.localStorage.removeItem(KEY_ROLE);
  window.localStorage.removeItem(KEY_USER);
}

export function canSeeTeam(role: Role | undefined): boolean {
  return role === "teacher" || role === "admin";
}
