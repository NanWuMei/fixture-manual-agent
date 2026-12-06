import hashlib
import re

import httpx

from app.core.config import get_settings
from app.core.errors import AppError, ErrorCode
from app.core.logging import logger


def embedding_cache_key() -> str:
    settings = get_settings()
    value = f"{settings.embedding_provider}:{settings.embedding_model}"
    return re.sub(r"[^a-zA-Z0-9_-]+", "_", value).strip("_")


class HashEmbedding:
    """确定性伪向量（仅用于测试）：同一文本永远得到同一向量，相似文本向量接近。"""

    dim = 64

    def __init__(self, cache_dir: str | None = None) -> None:
        pass

    def embed(self, texts: list[str]) -> list[list[float]]:
        out = []
        for text in texts:
            buckets = [0.0] * self.dim
            tokens = [text[i : i + 2] for i in range(0, len(text), 2)] or [text]
            for tok in tokens:
                digest = hashlib.md5(tok.encode("utf-8")).digest()
                idx, sign = digest[0] % self.dim, 1.0 if digest[1] % 2 else -1.0
                buckets[idx] += sign
            norm = sum(x * x for x in buckets) ** 0.5 or 1.0
            out.append([x / norm for x in buckets])
        return out

    @property
    def dimension(self) -> int:
        return self.dim


class FastembedEmbedding:
    """本地 ONNX 嵌入（fastembed），无需外部 Key。"""

    def __init__(self, model: str, cache_dir: str | None = None) -> None:
        import os

        # 国内网络直连 HuggingFace 易超时，默认走镜像（可被外部 HF_ENDPOINT 覆盖）
        os.environ.setdefault("HF_ENDPOINT", "https://hf-mirror.com")
        from fastembed import TextEmbedding

        kwargs = {"cache_dir": cache_dir} if cache_dir else {}
        self._model = TextEmbedding(model, **kwargs)

    def embed(self, texts: list[str]) -> list[list[float]]:
        # 分批推理：一次性传入大列表会被 onnxruntime 吃掉数 GB 内存（veFaaS 实测 3.5G+）
        out: list[list[float]] = []
        for i in range(0, len(texts), 32):
            batch = texts[i : i + 32]
            out.extend([[float(x) for x in vec] for vec in self._model.embed(batch)])
        return out

    @property
    def dimension(self) -> int:
        return self._model.dimension


class DashscopeEmbedding:
    """阿里云百炼兼容模式 embedding。"""

    def __init__(self, model: str) -> None:
        s = get_settings()
        self.model = model
        self.base_url = s.llm_base_url.rstrip("/")
        self.api_key = s.llm_api_key

    def embed(self, texts: list[str]) -> list[list[float]]:
        resp = httpx.post(
            f"{self.base_url}/embeddings",
            headers={"Authorization": f"Bearer {self.api_key}"},
            json={"model": self.model, "input": texts},
            timeout=60,
        )
        if resp.status_code >= 400:
            raise AppError(ErrorCode.LLM_ERROR, f"Embedding 服务错误：HTTP {resp.status_code}：{resp.text[:500]}", 502)
        data = resp.json()
        items = sorted(data["data"], key=lambda x: x["index"])
        return [item["embedding"] for item in items]

    @property
    def dimension(self) -> int:
        return 0  # 由响应决定，Chroma 端不依赖


_embedding = None


def get_embedding():
    global _embedding
    if _embedding is None:
        s = get_settings()
        provider = s.embedding_provider
        if provider == "hash":
            _embedding = HashEmbedding()
        elif provider == "dashscope":
            _embedding = DashscopeEmbedding(s.embedding_model)
        else:
            logger.info("加载本地 embedding 模型：%s", s.embedding_model)
            _embedding = FastembedEmbedding(s.embedding_model)
    return _embedding


def reset_embedding() -> None:
    global _embedding
    _embedding = None
