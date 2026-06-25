from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import UTC, datetime


@dataclass(slots=True)
class ChunkCandidate:
    chunk_index: int
    content: str
    summary: str
    keywords: list[str]
    token_count: int
    created_at: datetime


def _normalize_paragraphs(content: str) -> list[str]:
    paragraphs = [part.strip() for part in re.split(r"\n{2,}", content) if part.strip()]
    return paragraphs or [content.strip()]


def _split_large_paragraph(paragraph: str, max_chars: int) -> Iterable[str]:
    if len(paragraph) <= max_chars:
        yield paragraph
        return

    buffer = ""
    for sentence in re.split(r"(?<=[。！？!?；;])", paragraph):
        sentence = sentence.strip()
        if not sentence:
            continue
        if len(buffer) + len(sentence) <= max_chars:
            buffer += sentence
            continue
        if buffer:
            yield buffer
        buffer = sentence

    if buffer:
        yield buffer


def _extract_keywords(content: str, limit: int = 8) -> list[str]:
    matches = re.findall(r"[A-Za-z0-9_-]{2,}|[\u4e00-\u9fff]{2,8}", content)
    ordered: list[str] = []
    for match in matches:
        if match not in ordered:
            ordered.append(match)
        if len(ordered) == limit:
            break
    return ordered


def build_chunks(content: str, max_chars: int = 600) -> list[ChunkCandidate]:
    chunks: list[ChunkCandidate] = []
    now = datetime.now(UTC)

    for paragraph in _normalize_paragraphs(content):
        for piece in _split_large_paragraph(paragraph, max_chars=max_chars):
            normalized = piece.strip()
            if not normalized:
                continue
            chunks.append(
                ChunkCandidate(
                    chunk_index=len(chunks),
                    content=normalized,
                    summary=normalized[:120],
                    keywords=_extract_keywords(normalized),
                    token_count=len(normalized),
                    created_at=now,
                )
            )

    return chunks
