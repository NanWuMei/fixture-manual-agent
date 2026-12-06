from dataclasses import dataclass

import chromadb

from app.core.config import get_settings
from app.services.embeddings import embedding_cache_key, get_embedding

# PRD 五库
COLLECTIONS = {
    "零件图纸": "part_drawings",
    "工艺数据": "process_data",
    "夹具结构": "fixture_atlas",
    "标准件": "standards",
    "范文": "exemplars",
}


@dataclass
class RetrievedChunk:
    chunk_pk: int
    content: str
    metadata: dict
    score: float


class VectorStore:
    """Chroma 持久化封装：五库五 collection，向量由外部 embedding 显式提供。"""

    def __init__(self, chroma_dir: str | None = None) -> None:
        s = get_settings()
        self._client = chromadb.PersistentClient(path=chroma_dir or s.chroma_abs)
        self._cols: dict[str, chromadb.Collection] = {}

    def _col(self, name: str):
        if name not in self._cols:
            physical_name = f"{name}_{embedding_cache_key()}"
            self._cols[name] = self._client.get_or_create_collection(
                name=physical_name, metadata={"hnsw:space": "cosine"}
            )
        return self._cols[name]

    def upsert(self, collection: str, ids: list[str], texts: list[str], metadatas: list[dict]) -> None:
        embeddings = get_embedding().embed(texts)
        clean_meta = [{k: v for k, v in m.items() if isinstance(v, (str, int, float, bool))} for m in metadatas]
        self._col(collection).upsert(ids=ids, documents=texts, metadatas=clean_meta, embeddings=embeddings)

    def delete_document(self, collection: str, doc_key: str) -> None:
        col = self._col(collection)
        col.delete(where={"doc_key": doc_key})

    def has_document(self, collection: str, doc_key: str) -> bool:
        result = self._col(collection).get(where={"doc_key": doc_key}, limit=1, include=[])
        return bool(result["ids"])

    def query(
        self,
        collection: str,
        query_text: str,
        top_k: int = 10,
        where: dict | None = None,
    ) -> list[RetrievedChunk]:
        col = self._col(collection)
        q_emb = get_embedding().embed([query_text])[0]
        result = col.query(
            query_embeddings=[q_emb],
            n_results=top_k,
            where=where or None,
            include=["documents", "metadatas", "distances"],
        )
        chunks: list[RetrievedChunk] = []
        for doc, meta, dist in zip(
            result["documents"][0], result["metadatas"][0], result["distances"][0]
        ):
            meta = dict(meta or {})
            chunks.append(
                RetrievedChunk(
                    chunk_pk=int(meta.get("chunk_pk", 0)),
                    content=doc or "",
                    metadata=meta,
                    score=1.0 - float(dist),
                )
            )
        return chunks


_store: VectorStore | None = None


def get_store() -> VectorStore:
    global _store
    if _store is None:
        _store = VectorStore()
    return _store


def reset_store() -> None:
    global _store
    _store = None
