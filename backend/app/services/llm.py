import asyncio
import time
from dataclasses import dataclass

import httpx
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import AppError, ErrorCode
from app.core.logging import logger
from app.models import LlmCall


@dataclass
class ChatResult:
    content: str
    prompt_tokens: int = 0
    completion_tokens: int = 0


class LlmClient:
    """OpenAI 兼容协议的异步 LLM 客户端，含指数退避重试与用量落库。"""

    def __init__(self) -> None:
        s = get_settings()
        self.base_url = s.llm_base_url.rstrip("/")
        self.api_key = s.llm_api_key
        self.model = s.llm_model
        self.timeout = s.llm_timeout_seconds
        self.max_retries = s.llm_max_retries
        self.enable_thinking = s.llm_enable_thinking
        self._client: httpx.AsyncClient | None = None

    def _get_client(self) -> httpx.AsyncClient:
        if self._client is None or self._client.is_closed:
            self._client = httpx.AsyncClient(timeout=self.timeout)
        return self._client

    async def aclose(self) -> None:
        if self._client is not None and not self._client.is_closed:
            await self._client.aclose()

    async def chat(
        self,
        messages: list[dict],
        *,
        purpose: str,
        manual_id: int | None = None,
        session: Session | None = None,
        temperature: float | None = None,
        max_tokens: int | None = None,
        response_format: dict | None = None,
    ) -> ChatResult:
        body: dict = {
            "model": self.model,
            "messages": messages,
            "enable_thinking": self.enable_thinking,
        }
        if temperature is not None:
            body["temperature"] = temperature
        if max_tokens is not None:
            body["max_tokens"] = max_tokens
        if response_format is not None:
            body["response_format"] = response_format

        last_err: Exception | None = None
        for attempt in range(self.max_retries + 1):
            started = time.monotonic()
            error_type: str | None = None
            try:
                resp = await self._get_client().post(
                    f"{self.base_url}/chat/completions",
                    headers={
                        "Authorization": f"Bearer {self.api_key}",
                        "Content-Type": "application/json",
                    },
                    json=body,
                )
                if resp.status_code in (429, 500, 502, 503, 504):
                    raise httpx.HTTPStatusError(
                        f"HTTP {resp.status_code}", request=resp.request, response=resp
                    )
                if resp.status_code >= 400:
                    error_type = f"HTTP_{resp.status_code}"
                    self._log(session, purpose, manual_id, started, 0, 0, error_type)
                    raise AppError(
                        ErrorCode.LLM_ERROR,
                        f"模型服务返回错误（HTTP {resp.status_code}）：{resp.text[:500]}",
                        http_status=502,
                    )
                data = resp.json()
                choice = data["choices"][0]
                message = choice["message"]
                content = message.get("content") or ""
                usage = data.get("usage", {})
                self._log(
                    session,
                    purpose,
                    manual_id,
                    started,
                    usage.get("prompt_tokens", 0),
                    usage.get("completion_tokens", 0),
                    None,
                )
                return ChatResult(
                    content=content,
                    prompt_tokens=usage.get("prompt_tokens", 0),
                    completion_tokens=usage.get("completion_tokens", 0),
                )
            except AppError:
                raise
            except Exception as exc:  # httpx 超时 / 网络错误 / 5xx
                last_err = exc
                error_type = type(exc).__name__
                self._log(session, purpose, manual_id, started, 0, 0, error_type)
                if attempt < self.max_retries:
                    wait = 2**attempt
                    logger.warning("LLM 调用失败（%s），%ss 后第 %d 次重试", exc, wait, attempt + 1)
                    await asyncio.sleep(wait)
                    continue
        raise AppError(
            ErrorCode.LLM_ERROR,
            f"模型调用失败（重试 {self.max_retries} 次后仍失败）：{type(last_err).__name__}",
            http_status=502,
        )

    def _log(
        self,
        session: Session | None,
        purpose: str,
        manual_id: int | None,
        started: float,
        prompt_tokens: int,
        completion_tokens: int,
        error_type: str | None,
    ) -> None:
        if session is None:
            return
        try:
            session.add(
                LlmCall(
                    purpose=purpose,
                    manual_id=manual_id,
                    model=self.model,
                    duration_ms=int((time.monotonic() - started) * 1000),
                    prompt_tokens=prompt_tokens,
                    completion_tokens=completion_tokens,
                    error_type=error_type,
                )
            )
            session.commit()
        except Exception:
            session.rollback()
            logger.exception("LLM 调用日志落库失败")


_llm_client: LlmClient | None = None


def get_llm() -> LlmClient:
    global _llm_client
    if _llm_client is None:
        _llm_client = LlmClient()
    return _llm_client


def reset_llm() -> None:
    global _llm_client
    _llm_client = None
