"""句子级溯源：正文句子 ↔ 检索分块的字符 n-gram 重叠匹配（确定性，可单测）。"""
import re

_SENT_SPLIT = re.compile(r"(?<=[。；！？\n])")
EXCERPT_LEN = 120


def split_sentences(content: str) -> list[str]:
    return [s.strip() for s in _SENT_SPLIT.split(content) if s.strip()]


def _ngrams(text: str, n: int = 3) -> set[str]:
    text = re.sub(r"\s+", "", text)
    if len(text) < n:
        return {text} if text else set()
    return {text[i : i + n] for i in range(len(text) - n + 1)}


def _containment(a: str, b: str) -> float:
    """a 的 n-gram 被 b 覆盖的比例。"""
    ga, gb = _ngrams(a), _ngrams(b)
    if not ga:
        return 0.0
    return len(ga & gb) / len(ga)


def build_source_map(content: str, retrieved: list) -> list[dict]:
    """返回 [{sentence, refs:[{chunk_pk, source, page, excerpt}]}]。

    retrieved 元素需有 chunk_pk / content / metadata(source, page)。
    保守匹配：句子被某分块覆盖比例 ≥0.35 才标注，避免误标。
    """
    sentences = split_sentences(content)
    result: list[dict] = []
    for sent in sentences:
        if len(sent) < 8:  # 过短句无信息量，不标
            continue
        refs = []
        for chunk in retrieved:
            cover = _containment(sent, chunk.content)
            if cover >= 0.35:
                meta = chunk.metadata or {}
                excerpt = chunk.content[:EXCERPT_LEN]
                refs.append(
                    {
                        "chunk_pk": int(meta.get("chunk_pk", chunk.chunk_pk)),
                        "source": meta.get("source", "未知来源"),
                        "page": int(meta.get("page", 0)),
                        "excerpt": excerpt + ("…" if len(chunk.content) > EXCERPT_LEN else ""),
                    }
                )
        if refs:
            # 只保留覆盖度最高的 2 个来源
            refs.sort(key=lambda r: -_containment(sent, r["excerpt"] + r.get("source", "")))
            result.append({"sentence": sent, "refs": refs[:2]})
    return result


def lookup_sources(source_map: list[dict], sentence: str) -> list[dict]:
    """按句子文本查溯源（供 GET sources 接口）。"""
    key = sentence.strip()
    for item in source_map or []:
        if item["sentence"] == key:
            return item["refs"]
    # 宽松匹配：句子被包含或包含存储句
    for item in source_map or []:
        stored = item["sentence"]
        if key and (key in stored or stored in key):
            return item["refs"]
    return []
