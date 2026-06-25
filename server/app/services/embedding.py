from __future__ import annotations

import hashlib
import math

from app.core.config import settings


def embed_text(text: str) -> list[float]:
    """Generate a deterministic local embedding for demo retrieval flows."""

    dimensions = settings.embedding_dimension
    vector = [0.0] * dimensions
    normalized = text.strip().lower()
    if not normalized:
        return vector

    for token in _tokenize(normalized):
        digest = hashlib.sha256(token.encode("utf-8")).digest()
        index = int.from_bytes(digest[:4], "big") % dimensions
        magnitude = 1.0 + (digest[5] / 255.0)
        vector[index] += magnitude

    norm = math.sqrt(sum(value * value for value in vector))
    if norm == 0:
        return vector

    return [value / norm for value in vector]


def _tokenize(text: str) -> list[str]:
    tokens: list[str] = []
    buffer = ""

    for char in text:
        if char.isascii() and char.isalnum():
            buffer += char
            continue
        if buffer:
            tokens.append(buffer)
            buffer = ""
        if "\u4e00" <= char <= "\u9fff":
            tokens.append(char)

    if buffer:
        tokens.append(buffer)

    chinese_sequences = _collect_chinese_sequences(text)
    for sequence in chinese_sequences:
        tokens.extend(_slice_ngrams(sequence, size=2))
        tokens.extend(_slice_ngrams(sequence, size=3))

    deduplicated: list[str] = []
    for token in tokens:
        if token and token not in deduplicated:
            deduplicated.append(token)

    return deduplicated or [text]


def _collect_chinese_sequences(text: str) -> list[str]:
    sequences: list[str] = []
    buffer = ""

    for char in text:
        if "\u4e00" <= char <= "\u9fff":
            buffer += char
            continue
        if len(buffer) >= 2:
            sequences.append(buffer)
        buffer = ""

    if len(buffer) >= 2:
        sequences.append(buffer)

    return sequences


def _slice_ngrams(text: str, size: int) -> list[str]:
    if len(text) <= size:
        return [text]
    return [text[index : index + size] for index in range(len(text) - size + 1)]
