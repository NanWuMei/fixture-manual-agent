"""入库编排：解析 → 清洗 → 分块 → 元数据 → 五库路由 → Chroma。"""
import uuid
from datetime import date
from pathlib import Path

from sqlalchemy.orm import Session

from app.core.logging import logger
from app.models import Chunk, Document
from app.services.ingest.chunk import ChunkItem, chunk_markdown, chunk_plain
from app.services.ingest.clean import clean_document
from app.services.ingest.parse import ParsedDocument, ScannedPdfError, parse_by_type
from app.services.rag.store import COLLECTIONS, get_store

DEFAULT_CATEGORY = "范文"


def route_collection(content_category: str | None) -> str:
    """content_category（中文）→ Chroma collection 名。"""
    cat = content_category or DEFAULT_CATEGORY
    return COLLECTIONS.get(cat, COLLECTIONS[DEFAULT_CATEGORY])


def build_chunk_metadata(
    *,
    chunk_no: int,
    source: str,
    category: str,
    item: ChunkItem,
    extra: dict,
) -> dict:
    return {
        "chunk_id": str(uuid.uuid4())[:12],
        "chunk_no": chunk_no,
        "source": source,
        "chunk_type": item.chunk_type,
        "content_category": category,
        "section_title": item.section_title,
        "page": item.page,
        "last_updated": extra.get("last_updated") or str(date.today()),
        "owner": extra.get("owner", "教研室-工艺组"),
        "review_cycle": extra.get("review_cycle", "6个月"),
    }


def ingest_document(
    session: Session,
    *,
    file_path: str,
    filename: str,
    file_type: str,
    content_category: str | None = None,
    is_preset: bool = False,
    owner: str = "教研室-工艺组",
    doc: Document | None = None,
) -> Document:
    """完整入库流程；解析失败时 Document 标记 failed 并抛出。

    传入 doc 复用已有行（如上传接口先建行的场景）；否则新建。
    """
    if doc is None:
        doc = Document(
            filename=filename,
            file_path=file_path,
            file_type=file_type,
            status="parsing",
            is_preset=is_preset,
        )
        session.add(doc)
        session.commit()
    else:
        doc.status = "parsing"
        session.commit()

    category = content_category or DEFAULT_CATEGORY
    try:
        parsed = parse_by_type(file_path, file_type)
        page_texts = [p.text for p in parsed.pages] or [parsed.text]
        cleaned_pages, tables, last_updated = clean_document(page_texts)
        _persist_chunks(
            session,
            doc=doc,
            parsed=parsed,
            cleaned_pages=cleaned_pages,
            tables=tables,
            category=category,
            last_updated=last_updated,
            owner=owner,
        )
        doc.status = "parsed"
    except ScannedPdfError as exc:
        session.query(Chunk).filter(Chunk.document_id == doc.id).delete()
        doc.status, doc.error_msg = "failed", str(exc)
        session.commit()
        raise
    except Exception as exc:
        logger.exception("文档解析失败：%s", filename)
        session.query(Chunk).filter(Chunk.document_id == doc.id).delete()
        doc.status, doc.error_msg = "failed", f"解析失败：{type(exc).__name__}"
        session.commit()
        raise
    session.commit()
    return doc


def _persist_chunks(
    session: Session,
    *,
    doc: Document,
    parsed: ParsedDocument,
    cleaned_pages: list[str],
    tables: list[str],
    category: str,
    last_updated: str | None,
    owner: str,
) -> None:
    items: list[ChunkItem] = []
    if doc.file_type == "md":
        for page_text in cleaned_pages:
            items += chunk_markdown(page_text, 500, 100)
    else:
        for i, page_text in enumerate(parsed.pages):
            for it in chunk_plain(page_text.text, 500, 100):
                it.page = page_text.page
                items.append(it)
    for t in tables:
        items.append(ChunkItem(t, "Table"))

    collection = route_collection(category)
    store = get_store()
    texts, metas, ids = [], [], []
    rows: list[Chunk] = []
    for no, item in enumerate(items, start=1):
        meta = build_chunk_metadata(
            chunk_no=no,
            source=doc.filename,
            category=category,
            item=item,
            extra={"last_updated": last_updated, "owner": owner},
        )
        row = Chunk(
            document_id=doc.id,
            chunk_no=no,
            content=item.text,
            metadata_json=meta,
            collection=collection,
        )
        session.add(row)
        rows.append(row)
        session.flush()
        chroma_id = f"doc{doc.id}_chk{row.id}"
        row.chroma_id = chroma_id
        meta["doc_key"] = f"doc{doc.id}"
        meta["chunk_pk"] = row.id
        texts.append(item.text)
        metas.append(meta)
        ids.append(chroma_id)
    session.flush()
    if texts:
        store.upsert(collection, ids, texts, metas)
