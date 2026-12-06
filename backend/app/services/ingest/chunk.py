"""分块：按标题（章节）优先切分，再按 chunk_size/overlap 窗口切。"""
import re
from dataclasses import dataclass

_HEADING = re.compile(r"^(#{1,6})\s+(.+)$", re.M)


@dataclass
class ChunkItem:
    text: str
    chunk_type: str  # Section / Table
    section_title: str = ""
    page: int = 0


def _windows(text: str, size: int, overlap: int) -> list[str]:
    text = text.strip()
    if len(text) <= size:
        return [text] if text else []
    out, start = [], 0
    step = size - overlap
    while start < len(text):
        out.append(text[start : start + size])
        if start + size >= len(text):
            break
        start += step
    return out


def chunk_markdown(text: str, chunk_size: int = 500, overlap: int = 100) -> list[ChunkItem]:
    """Markdown：按标题切成章节，章节内再按窗口切；保留章节标题作元数据。"""
    items: list[ChunkItem] = []
    matches = list(_HEADING.finditer(text))
    if not matches:
        return [ChunkItem(t, "Section") for t in _windows(text, chunk_size, overlap) if t.strip()]

    # 正文开头（第一个标题之前）
    pre = text[: matches[0].start()].strip()
    if pre:
        items += [ChunkItem(t, "Section", "前言") for t in _windows(pre, chunk_size, overlap)]

    for i, m in enumerate(matches):
        title = m.group(2).strip()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        body = text[m.end() : end].strip()
        if not body:
            continue
        windows = _windows(f"{title}\n{body}", chunk_size, overlap)
        items += [ChunkItem(t, "Section", title) for t in windows if t.strip()]
    return items


def chunk_plain(text: str, chunk_size: int = 500, overlap: int = 100) -> list[ChunkItem]:
    return [ChunkItem(t, "Section") for t in _windows(text, chunk_size, overlap) if t.strip()]
