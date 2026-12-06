import type { SseEvent } from "./types";
import { AppError, authHeaders, normalizeError } from "./api";

// SSE 必须直连后端：Next.js dev 的 rewrites 代理会缓冲流式响应（帧全部攒到结束才放行）。
// 开发环境在 .env.local 设 NEXT_PUBLIC_API_BASE=http://localhost:8000；
// 部署时若同源代理无缓冲问题可留空走同源。
const SSE_BASE = process.env.NEXT_PUBLIC_API_BASE ?? "";

export type SseHandler = (event: SseEvent) => void | Promise<void>;

/**
 * POST + Fetch Streaming 读取 SSE（event: x / data: json 帧）。
 * 断线/异常通过 onError 上抛归一化错误；正常结束返回 true。
 */
export async function postSSE(path: string, onEvent: SseHandler): Promise<boolean> {
  let resp: Response;
  try {
    resp = await fetch(`${SSE_BASE}/api/v1${path}`, { method: "POST", headers: authHeaders() });
  } catch (err) {
    throw normalizeError(err);
  }
  if (!resp.ok || !resp.body) {
    const err = await normalizeHttpError(resp);
    throw err;
  }
  const reader = resp.body.getReader();
  const decoder = new TextDecoder();
  let buf = "";
  let eventName = "";
  let sawDoneOrError = false;
  for (;;) {
    const { done, value } = await reader.read();
    if (done) break;
    buf += decoder.decode(value, { stream: true });
    let idx: number;
    while ((idx = buf.indexOf("\n\n")) >= 0) {
      const frame = buf.slice(0, idx);
      buf = buf.slice(idx + 2);
      const em = frame.match(/^event: (.+)$/m);
      const dm = frame.match(/^data: (.+)$/m);
      if (em) eventName = em[1].trim();
      if (dm && eventName) {
        let parsed: SseEvent;
        try {
          parsed = JSON.parse(dm[1]) as SseEvent;
        } catch {
          continue;
        }
        if (!parsed.type) Object.assign(parsed, { type: eventName });
        await onEvent(parsed);
        if (parsed.type === "done" || parsed.type === "error") sawDoneOrError = true;
        eventName = "";
      }
    }
  }
  return sawDoneOrError;
}

async function normalizeHttpError(resp: Response): Promise<AppError> {
  let code = `HTTP_${resp.status}`;
  let message = `HTTP ${resp.status}`;
  try {
    const data = await resp.json();
    if (data?.error?.code) {
      code = data.error.code;
      message = data.error.message ?? message;
    }
  } catch {
    // ignore
  }
  return new AppError({
    code,
    message,
    userMessage: message,
    retryable: resp.status >= 500,
  });
}
