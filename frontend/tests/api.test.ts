import { afterEach, describe, expect, it, vi } from "vitest";
import { AppError, normalizeError } from "@/lib/api";

describe("错误归一化", () => {
  afterEach(() => vi.unstubAllGlobals());

  it("AppError 原样返回", () => {
    const err = new AppError({ code: "X", message: "m", userMessage: "u", retryable: false });
    expect(normalizeError(err)).toBe(err);
  });

  it("网络层 TypeError → NETWORK_ERROR 且可重试", () => {
    const err = normalizeError(new TypeError("fetch failed"));
    expect(err.code).toBe("NETWORK_ERROR");
    expect(err.retryable).toBe(true);
    expect(err.userMessage).toContain("网络");
  });

  it("AbortError → TIMEOUT 且可重试", () => {
    const err = normalizeError(new DOMException("aborted", "AbortError"));
    expect(err.code).toBe("TIMEOUT");
    expect(err.retryable).toBe(true);
  });

  it("未知异常 → UNKNOWN 不可重试，携带 requestId", () => {
    const err = normalizeError(new Error("boom"), "req123");
    expect(err.code).toBe("UNKNOWN");
    expect(err.retryable).toBe(false);
    expect(err.requestId).toBe("req123");
  });

  it("api() 把后端统一错误结构转为 AppError 并映射 userMessage", async () => {
    const { api } = await import("@/lib/api");
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        new Response(JSON.stringify({ error: { code: "UNSUPPORTED_FORMAT", message: "格式不行" } }), {
          status: 415,
        }),
      ),
    );
    const err = (await api("/documents").catch((e: unknown) => e)) as AppError;
    expect(err).toBeInstanceOf(AppError);
    expect(err.code).toBe("UNSUPPORTED_FORMAT");
    expect(err.userMessage).toContain("PDF");
    expect(err.retryable).toBe(false);
  });

  it("api() 5xx 可重试", async () => {
    const { api } = await import("@/lib/api");
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        new Response(JSON.stringify({ error: { code: "LLM_ERROR", message: "模型错误" } }), {
          status: 502,
        }),
      ),
    );
    const err = (await api("/manuals").catch((e: unknown) => e)) as AppError;
    expect(err.retryable).toBe(true);
  });
});
