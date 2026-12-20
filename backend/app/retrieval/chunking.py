"""Document chunking for knowledge-base retrieval.

Splits document text into overlapping chunks while preferring paragraph,
line, and word boundaries. Provider-independent: no embeddings or vector
stores are involved here.
"""

from dataclasses import dataclass

from app.models import KnowledgeDocument

DEFAULT_CHUNK_SIZE = 800
DEFAULT_OVERLAP = 150


@dataclass(frozen=True)
class DocumentChunk:
    """One chunk of a knowledge document, traceable to its source."""

    doc_id: str
    title: str
    audience: str | None
    version: str | None
    source_path: str | None
    chunk_index: int
    text: str


def _validate(chunk_size: int, overlap: int) -> None:
    if chunk_size <= 0:
        raise ValueError("chunk_size must be greater than 0")
    if overlap < 0:
        raise ValueError("overlap must be greater than or equal to 0")
    if overlap >= chunk_size:
        raise ValueError("overlap must be smaller than chunk_size")


def _choose_break(text: str, start: int, end: int) -> int:
    """Pick a break offset within (start, end], preferring paragraph > line > space."""
    window = text[start:end]
    # Only consider breaks in the back half so chunks stay reasonably sized.
    min_offset = max(1, len(window) // 2)
    for separator in ("\n\n", "\n", " "):
        pos = window.rfind(separator, min_offset)
        if pos != -1:
            return start + pos + len(separator)
    return end


def chunk_text(text: str, chunk_size: int = DEFAULT_CHUNK_SIZE, overlap: int = DEFAULT_OVERLAP) -> list[str]:
    """Split text into overlapping chunks of at most ~chunk_size characters."""
    _validate(chunk_size, overlap)
    if not text or not text.strip():
        return []
    if len(text) <= chunk_size:
        return [text]

    chunks: list[str] = []
    start = 0
    length = len(text)
    while start < length:
        end = min(start + chunk_size, length)
        if end < length:
            end = _choose_break(text, start, end)
        chunk = text[start:end]
        if chunk:
            chunks.append(chunk)
        if end >= length:
            break
        # Next window overlaps the previous one by `overlap` characters.
        next_start = end - overlap
        start = next_start if next_start > start else start + 1
    return chunks


def chunk_document(
    document: KnowledgeDocument,
    chunk_size: int = DEFAULT_CHUNK_SIZE,
    overlap: int = DEFAULT_OVERLAP,
) -> list[DocumentChunk]:
    """Split a KnowledgeDocument into DocumentChunks with source metadata."""
    texts = chunk_text(document.content or "", chunk_size=chunk_size, overlap=overlap)
    return [
        DocumentChunk(
            doc_id=document.doc_id,
            title=document.title,
            audience=document.audience,
            version=document.version,
            source_path=document.source_path,
            chunk_index=index,
            text=chunk_text_value,
        )
        for index, chunk_text_value in enumerate(texts)
    ]
