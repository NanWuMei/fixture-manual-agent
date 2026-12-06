// 集中式 API 层：统一鉴权头、超时、错误归一化。

export interface AppErrorShape {
  code: string;
  message: string;
  userMessage: string;
  retryable: boolean;
  requestId?: string;
}

export class AppError extends Error implements AppErrorShape {
  code: string;
  userMessage: string;
  retryable: boolean;
  requestId?: string;

  constructor(shape: AppErrorShape) {
    super(shape.message);
    this.name = "AppError";
    this.code = shape.code;
    this.userMessage = shape.userMessage;
    this.retryable = shape.retryable;
    this.requestId = shape.requestId;
  }
}

const API_BASE = process.env.NEXT_PUBLIC_API_BASE ?? "";
const DEFAULT_TIMEOUT_MS = 30_000;
// 密钥严禁使用 NEXT_PUBLIC_ 前缀；本阶段无密钥。

export function authHeaders(): Record<string, string> {
  if (typeof window === "undefined") return {};
  const token = window.localStorage.getItem("session_token");
  return token ? { Authorization: `Bearer ${token}` } : {};
}

function toUserMessage(code: string, fallback: string): string {
  switch (code) {
    case "UNSUPPORTED_FORMAT":
      return "文件格式不支持，请上传 PDF、Word 或 Markdown";
    case "FILE_TOO_LARGE":
      return "文件超出大小限制（最大 100MB）";
    case "NOT_FOUND":
      return "请求的内容不存在或已被删除";
    case "INVALID_STATE":
      return "当前状态不允许该操作";
    case "LLM_ERROR":
      return "AI 服务暂时不可用，请稍后重试";
    case "INVALID_PARAM":
      return "提交的内容不完整或有误";
    default:
      return fallback;
  }
}

/** 把任何底层异常归一化为 AppError。 */
export function normalizeError(err: unknown, requestId?: string): AppError {
  if (err instanceof AppError) return err;
  if (err instanceof DOMException && err.name === "AbortError") {
    return new AppError({
      code: "TIMEOUT",
      message: err.message,
      userMessage: "请求超时，请检查网络后重试",
      retryable: true,
      requestId,
    });
  }
  if (err instanceof TypeError) {
    // fetch 网络层失败（断网等）
    return new AppError({
      code: "NETWORK_ERROR",
      message: err.message,
      userMessage: "网络连接异常，请检查网络后重试",
      retryable: true,
      requestId,
    });
  }
  const message = err instanceof Error ? err.message : String(err);
  return new AppError({
    code: "UNKNOWN",
    message,
    userMessage: toUserMessage("UNKNOWN", "操作失败，请稍后重试"),
    retryable: false,
    requestId,
  });
}

interface RequestOptions {
  method?: "GET" | "POST" | "PUT" | "DELETE";
  body?: unknown;
  formData?: FormData;
  timeoutMs?: number;
}

export async function api<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const { method = "GET", body, formData, timeoutMs = DEFAULT_TIMEOUT_MS } = options;
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  const requestId = crypto.randomUUID().slice(0, 8);
  try {
    const headers: Record<string, string> = { ...authHeaders() };
    let payload: BodyInit | undefined;
    if (formData) {
      payload = formData;
    } else if (body !== undefined) {
      headers["Content-Type"] = "application/json";
      payload = JSON.stringify(body);
    }
    const resp = await fetch(`${API_BASE}/api/v1${path}`, {
      method,
      headers,
      body: payload,
      signal: controller.signal,
    });
    if (!resp.ok) {
      let code = `HTTP_${resp.status}`;
      let message = `HTTP ${resp.status}`;
      try {
        const data = await resp.json();
        if (data?.error?.code) {
          code = data.error.code;
          message = data.error.message ?? message;
        }
      } catch {
        // 非 JSON 错误体，保留默认
      }
      throw new AppError({
        code,
        message,
        userMessage: toUserMessage(code, `请求失败（${resp.status}）`),
        retryable: resp.status >= 500 || resp.status === 429,
        requestId,
      });
    }
    if (resp.status === 204) return undefined as T;
    return (await resp.json()) as T;
  } catch (err) {
    throw normalizeError(err, requestId);
  } finally {
    clearTimeout(timer);
  }
}
