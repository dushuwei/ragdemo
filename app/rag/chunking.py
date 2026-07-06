from __future__ import annotations

import re


SENTENCE_SPLIT_RE = re.compile(r"(?<=[。！？!?；;])")


def _split_units(content: str) -> list[str]:
    units: list[str] = []
    for paragraph in content.splitlines():
        paragraph = paragraph.strip()
        if not paragraph:
            continue
        parts = [part.strip() for part in SENTENCE_SPLIT_RE.split(paragraph) if part.strip()]
        units.extend(parts or [paragraph])
    return units


def chunk_document(
    *,
    title: str,
    category: str | None,
    published_date: str | None,
    content: str,
    target_size: int = 700,
    overlap: int = 100,
) -> list[str]:
    prefix = f"标题: {title}\n栏目: {category or '未知'}\n日期: {published_date or '未知'}\n正文:\n"
    chunks: list[str] = []
    current = ""
    tail = ""

    for unit in _split_units(content):
        candidate = current + unit
        if current and len(candidate) > target_size:
            chunks.append(prefix + current.strip())
            tail = current[-overlap:] if overlap > 0 else ""
            current = (tail + unit).strip()
        else:
            current = candidate

    if current.strip():
        chunks.append(prefix + current.strip())

    seen = set()
    unique_chunks = []
    for chunk in chunks:
        if chunk not in seen:
            seen.add(chunk)
            unique_chunks.append(chunk)
    return unique_chunks
