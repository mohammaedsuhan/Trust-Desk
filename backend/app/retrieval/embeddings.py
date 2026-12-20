"""Embedding generation via a local Ollama server.

Provider-independent at the call site: callers pass DocumentChunk objects and
receive EmbeddedChunk objects. No database, FastAPI, or vector-store coupling.
"""

from dataclasses import dataclass

import httpx

from app.core.config import get_settings
from app.retrieval.chunking import DocumentChunk


class EmbeddingError(Exception):
    """Base error for embedding generation failures."""


class EmbeddingConnectionError(EmbeddingError):
    """Ollama could not be reached."""


class EmbeddingHTTPError(EmbeddingError):
    """Ollama returned a non-2xx HTTP status."""


class EmbeddingResponseError(EmbeddingError):
    """Ollama returned a malformed or unexpected payload."""


class EmbeddingDimensionError(EmbeddingError):
    """A returned vector does not match the expected dimension."""


@dataclass(frozen=True)
class EmbeddedChunk:
    """A DocumentChunk plus its embedding vector."""

    doc_id: str
    title: str
    audience: str | None
    version: str | None
    source_path: str | None
    chunk_index: int
    text: str
    embedding: tuple[float, ...]

    @classmethod
    def from_chunk(cls, chunk: DocumentChunk, embedding: list[float]) -> "EmbeddedChunk":
        return cls(
            doc_id=chunk.doc_id,
            title=chunk.title,
            audience=chunk.audience,
            version=chunk.version,
            source_path=chunk.source_path,
            chunk_index=chunk.chunk_index,
            text=chunk.text,
            embedding=tuple(embedding),
        )


class OllamaEmbedder:
    """Generates embeddings through Ollama's /api/embed endpoint."""

    def __init__(
        self,
        base_url: str | None = None,
        model: str | None = None,
        expected_dimensions: int | None = None,
        timeout_seconds: float | None = None,
    ) -> None:
        settings = get_settings()
        self.base_url = (base_url or settings.ollama_base_url).rstrip("/")
        self.model = model or settings.embedding_model
        self.expected_dimensions = (
            expected_dimensions
            if expected_dimensions is not None
            else settings.embedding_dimensions
        )
        self.timeout_seconds = (
            timeout_seconds
            if timeout_seconds is not None
            else settings.ollama_timeout_seconds
        )

    def embed_chunks(
        self, chunks: list[DocumentChunk] | tuple[DocumentChunk, ...]
    ) -> list[EmbeddedChunk]:
        """Embed a collection of chunks in one batched request.

        Returns EmbeddedChunk objects in the same order as the input.
        """
        if not chunks:
            return []

        payload = {
            "model": self.model,
            "input": [chunk.text for chunk in chunks],
        }
        embeddings = self._request_embeddings(payload, expected_count=len(chunks))
        return [
            EmbeddedChunk.from_chunk(chunk, embedding)
            for chunk, embedding in zip(chunks, embeddings)
        ]

    def embed_text(self, text: str) -> list[float]:
        """Embed a single raw text (e.g. a search query)."""
        if not text or not text.strip():
            raise EmbeddingResponseError("Cannot embed empty text")
        return self._request_embeddings(
            {"model": self.model, "input": text}, expected_count=1
        )[0]

    def _request_embeddings(self, payload: dict, expected_count: int) -> list[list[float]]:
        url = f"{self.base_url}/api/embed"
        try:
            response = httpx.post(url, json=payload, timeout=self.timeout_seconds)
        except httpx.HTTPError as exc:
            raise EmbeddingConnectionError(
                f"Could not reach Ollama at {self.base_url}: {exc}"
            ) from exc

        if response.status_code != 200:
            raise EmbeddingHTTPError(
                f"Ollama returned HTTP {response.status_code}: {response.text[:500]}"
            )

        try:
            body = response.json()
        except ValueError as exc:
            raise EmbeddingResponseError("Ollama returned non-JSON response") from exc

        embeddings = body.get("embeddings") if isinstance(body, dict) else None
        if not isinstance(embeddings, list) or len(embeddings) != expected_count:
            raise EmbeddingResponseError(
                f"Expected {expected_count} embedding(s), got "
                f"{len(embeddings) if isinstance(embeddings, list) else 'none'}"
            )

        for vector in embeddings:
            if (
                not isinstance(vector, list)
                or len(vector) != self.expected_dimensions
                or not all(isinstance(v, (int, float)) for v in vector)
            ):
                raise EmbeddingDimensionError(
                    f"Expected {self.expected_dimensions}-dimensional vectors "
                    f"from model '{self.model}'"
                )
        return embeddings
