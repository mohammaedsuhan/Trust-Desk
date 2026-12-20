"""Persistent vector storage for TrustDesk knowledge chunks via ChromaDB.

Stores precomputed embeddings only — embedding generation lives in
app.retrieval.embeddings. This module never calls Ollama.
"""

from pathlib import Path

import chromadb
from chromadb.config import Settings as ChromaSettings

from app.core.config import PROJECT_ROOT, get_settings
from app.retrieval.embeddings import EmbeddedChunk


def chunk_storage_id(chunk: EmbeddedChunk) -> str:
    """Stable unique ID for a chunk, e.g. 'KB-REFUND-001_chunk_0'."""
    return f"{chunk.doc_id}_chunk_{chunk.chunk_index}"


def _metadata(chunk: EmbeddedChunk) -> dict:
    """ChromaDB metadata accepts only str/int/float/bool — drop None values."""
    values = {
        "doc_id": chunk.doc_id,
        "title": chunk.title,
        "audience": chunk.audience,
        "version": chunk.version,
        "source_path": chunk.source_path,
        "chunk_index": chunk.chunk_index,
    }
    return {key: value for key, value in values.items() if value is not None}


class TrustDeskVectorStore:
    """Thin wrapper around a persistent ChromaDB collection."""

    def __init__(
        self,
        persist_dir: str | None = None,
        collection_name: str | None = None,
    ) -> None:
        settings = get_settings()
        raw_dir = persist_dir or settings.chroma_persist_dir
        path = Path(raw_dir)
        self.persist_dir = str(path if path.is_absolute() else PROJECT_ROOT / path)
        self.collection_name = collection_name or settings.chroma_collection_name

        self._client = chromadb.PersistentClient(
            path=self.persist_dir,
            settings=ChromaSettings(anonymized_telemetry=False),
        )
        self._collection = self._client.get_or_create_collection(
            name=self.collection_name
        )

    def upsert_chunks(self, chunks: list[EmbeddedChunk] | tuple[EmbeddedChunk, ...]) -> int:
        """Upsert embedded chunks. Returns the number of chunks written.

        Repeated calls with the same chunk IDs update existing records rather
        than creating duplicates.
        """
        if not chunks:
            return 0
        self._collection.upsert(
            ids=[chunk_storage_id(chunk) for chunk in chunks],
            embeddings=[list(chunk.embedding) for chunk in chunks],
            documents=[chunk.text for chunk in chunks],
            metadatas=[_metadata(chunk) for chunk in chunks],
        )
        return len(chunks)

    def query(
        self, embedding: list[float] | tuple[float, ...], top_k: int = 3
    ) -> list[dict]:
        """Return the top_k nearest chunks for a precomputed embedding.

        Each result contains chunk id, document text, metadata, and distance
        (lower is closer; the collection uses L2 distance — it is not a
        percentage or confidence score).
        """
        total = self.count()
        if total == 0 or top_k <= 0:
            return []
        n_results = min(top_k, total)
        result = self._collection.query(
            query_embeddings=[list(embedding)],
            n_results=n_results,
            include=["documents", "metadatas", "distances"],
        )
        matches = []
        for chunk_id, document, metadata, distance in zip(
            result["ids"][0],
            result["documents"][0],
            result["metadatas"][0],
            result["distances"][0],
        ):
            matches.append(
                {
                    "chunk_id": chunk_id,
                    "text": document,
                    "metadata": metadata or {},
                    "distance": float(distance),
                }
            )
        return matches

    def count(self) -> int:
        """Number of stored chunks in the collection."""
        return self._collection.count()

    def get_chunk(self, chunk_id: str) -> dict | None:
        """Fetch one stored chunk by its stable ID, or None."""
        result = self._collection.get(ids=[chunk_id], include=["documents", "metadatas", "embeddings"])
        if not result["ids"]:
            return None
        embeddings = result.get("embeddings")
        vector = embeddings[0] if embeddings is not None and len(embeddings) else None
        if vector is not None and hasattr(vector, "tolist"):
            vector = vector.tolist()
        return {
            "id": result["ids"][0],
            "document": result["documents"][0] if result.get("documents") else None,
            "metadata": result["metadatas"][0] if result.get("metadatas") else None,
            "embedding": vector,
        }

    def list_chunk_ids(self) -> list[str]:
        """All stored chunk IDs."""
        return list(self._collection.get(include=[])["ids"])

    def close(self) -> None:
        """Release the client. Persistent data remains on disk."""
        self._client.close()
