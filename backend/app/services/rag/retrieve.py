"""检索：五库路由 + 向量召回 + 分数兜底降级 + 简易重排。"""
from dataclasses import dataclass, field

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Chunk
from app.services.rag.store import COLLECTIONS, RetrievedChunk, get_store

# 兜底阈值（PRD 七）：Top 分数均低于该值 → 降级关键词模糊搜索
FALLBACK_SCORE = 0.65
TOP_N = 6


@dataclass
class RetrievalResult:
    chunks: list[RetrievedChunk] = field(default_factory=list)
    degraded: bool = False  # 已降级到关键词模糊搜索
    searched_collections: list[str] = field(default_factory=list)


def _keyword_fallback(session: Session, query: str, top_k: int = TOP_N) -> list[RetrievedChunk]:
    """字符 bigram 重叠率打分，在 SQLite 全量分块上做模糊匹配。"""
    q_tokens = {query[i : i + 2] for i in range(0, len(query), 2)}
    if not q_tokens:
        return []
    rows = session.execute(select(Chunk)).scalars().all()
    scored = []
    for row in rows:
        tokens = {row.content[i : i + 2] for i in range(0, len(row.content), 2)}
        if not tokens:
            continue
        overlap = len(q_tokens & tokens) / len(q_tokens)
        if overlap > 0.15:
            scored.append((overlap, row))
    scored.sort(key=lambda x: -x[0])
    out = []
    for overlap, row in scored[:top_k]:
        meta = dict(row.metadata_json)
        meta.setdefault("chunk_pk", row.id)
        out.append(RetrievedChunk(chunk_pk=row.id, content=row.content, metadata=meta, score=overlap))
    return out


def retrieve(
    session: Session,
    query: str,
    categories: list[str] | None = None,
    top_k: int = 10,
) -> RetrievalResult:
    """按 content_category 路由到对应 Chroma collection 检索。"""
    store = get_store()
    cats = categories or [DEFAULT_CAT]
    collection_names = []
    for cat in cats:
        if cat in COLLECTIONS:
            collection_names.append(COLLECTIONS[cat])
    if not collection_names:
        collection_names = [COLLECTIONS[DEFAULT_CAT]]

    all_chunks: list[RetrievedChunk] = []
    for name in dict.fromkeys(collection_names):
        all_chunks.extend(store.query(name, query, top_k=top_k))

    if all_chunks and max(c.score for c in all_chunks) >= FALLBACK_SCORE:
        # 重排：语义分 + 元数据加权（章节标题命中加分）
        q_tokens = {query[i : i + 2] for i in range(0, len(query), 2)}

        def rerank_key(c: RetrievedChunk) -> float:
            bonus = 0.0
            title = str(c.metadata.get("section_title", ""))
            if title and q_tokens & {title[i : i + 2] for i in range(0, len(title), 2)}:
                bonus += 0.05
            return c.score + bonus

        ranked = sorted(all_chunks, key=rerank_key, reverse=True)[:TOP_N]
        return RetrievalResult(chunks=ranked, degraded=False, searched_collections=collection_names)

    # 兜底：全文关键词模糊搜索
    fallback = _keyword_fallback(session, query)
    return RetrievalResult(
        chunks=fallback,
        degraded=True,
        searched_collections=collection_names,
    )


DEFAULT_CAT = "范文"


def scan_knowledge_coverage(session: Session, keywords: list[str]) -> dict[str, int]:
    """大纲生成前的素材探测：统计关键词在范例库中的命中分块数。"""
    store = get_store()
    coverage: dict[str, int] = {}
    for kw in keywords:
        hits = store.query(COLLECTIONS[DEFAULT_CAT], kw, top_k=3)
        coverage[kw] = sum(1 for h in hits if h.score >= FALLBACK_SCORE)
    return coverage
