"""正文生成 Agent：RAG 检索 → Prompt → LLM → 四段解析 → 溯源标注。"""
from sqlalchemy.orm import Session

from app.core.errors import AppError, ErrorCode
from app.core.logging import logger
from app.models import Chapter, Manual
from app.schemas import ChapterOutput
from app.services.agents.parser import ParseError, parse_chapter
from app.services.context import GlobalContext, render_prompt
from app.services.llm import get_llm
from app.services.rag.retrieve import DEFAULT_CAT, retrieve
from app.services.rag.source_map import build_source_map

MAX_PARSE_RETRIES = 1


def _fmt_materials(chunks) -> str:
    lines = []
    for i, c in enumerate(chunks, start=1):
        lines.append(f"M{i}【来源:{c.metadata.get('source', '?')}】\n{c.content}")
    return "\n\n".join(lines) if lines else "（本章无检索到专属素材，请基于通用知识撰写，数据不足处标注[待补充]）"


async def generate_chapter(session: Session, manual: Manual, chapter: Chapter) -> ChapterOutput:
    ctx = GlobalContext(manual)
    # 1. RAG 检索：章标题 + 节/目标题，提升真实成品素材的召回
    ch_outline = ctx.outline_chapter(chapter.index)
    section_titles = [s.get("title", "") for s in (ch_outline.get("sections") or [])]
    query = f"{chapter.title} {' '.join(chapter.key_points or [])} {' '.join(section_titles)}"
    chapter.rag_query = query
    result = retrieve(session, query, categories=[DEFAULT_CAT], top_k=10)
    materials = _fmt_materials(result.chunks)
    logger.info(
        "第%d章检索：%d 块，degraded=%s", chapter.index, len(result.chunks), result.degraded
    )

    vars = ctx.prompt_vars(chapter.index)
    vars["rag_materials"] = materials
    prompt = render_prompt("chapter.md", **vars)

    llm = get_llm()
    last_err: Exception | None = None
    for attempt in range(MAX_PARSE_RETRIES + 1):
        try:
            resp = await llm.chat(
                [{"role": "user", "content": prompt}],
                purpose="chapter",
                manual_id=manual.id,
                session=session,
                temperature=0.5,
            )
            output = parse_chapter(resp.content)
            break
        except ParseError as exc:
            last_err = exc
            if attempt < MAX_PARSE_RETRIES:
                prompt += "\n\n# Reminder\n上一次输出未使用规定的 @@@ 分隔符，请严格按格式重新输出。"
                continue
            raise AppError(ErrorCode.PARSE_ERROR, f"第{chapter.index}章正文解析失败：{exc}", 502)

    # 2. 溯源标注（确定性匹配）
    source_map = build_source_map(output.content, result.chunks)
    chapter.source_refs = [
        {
            "chunk_pk": c.chunk_pk,
            "source": c.metadata.get("source", "?"),
            "page": int(c.metadata.get("page", 0) or 0),
            "excerpt": c.content[:120],
        }
        for c in result.chunks
    ]
    chapter.source_map = source_map

    # 3. 落库
    if output.title:
        chapter.title = output.title
    chapter.content = output.content
    chapter.summary = output.summary
    chapter.bridge_sentence = output.bridge
    session.commit()
    return output
