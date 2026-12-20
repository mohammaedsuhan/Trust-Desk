"""Semantic knowledge-base search: query embedding -> ChromaDB query.

Keeps embedding generation (Ollama) separate from vector-store operations.
"""

from app.retrieval.embeddings import OllamaEmbedder
from app.retrieval.vector_store import TrustDeskVectorStore

_embedder: OllamaEmbedder | None = None
_store: TrustDeskVectorStore | None = None


def get_embedder() -> OllamaEmbedder:
    """Shared Ollama embedder instance (created lazily)."""
    global _embedder
    if _embedder is None:
        _embedder = OllamaEmbedder()
    return _embedder


def get_vector_store() -> TrustDeskVectorStore:
    """Shared vector store instance (created lazily)."""
    global _store
    if _store is None:
        _store = TrustDeskVectorStore()
    return _store


class RetrievalError(Exception):
    """Vector-store query failed."""


def search_knowledge(
    query: str,
    top_k: int,
    *,
    embedder: OllamaEmbedder,
    store: TrustDeskVectorStore,
) -> list[dict]:
    """Embed the query and return the nearest knowledge chunks.

    Each result dict contains chunk_id, doc_id, title, audience, version,
    source_path, chunk_index, text, and distance.
    """
    embedding = embedder.embed_text(query)
    try:
        matches = store.query(embedding, top_k=top_k)
    except Exception as exc:
        raise RetrievalError(f"Vector store query failed: {exc}") from exc

    results = []
    for match in matches:
        metadata = match["metadata"]
        results.append(
            {
                "chunk_id": match["chunk_id"],
                "doc_id": metadata.get("doc_id"),
                "title": metadata.get("title"),
                "audience": metadata.get("audience"),
                "version": metadata.get("version"),
                "source_path": metadata.get("source_path"),
                "chunk_index": metadata.get("chunk_index"),
                "text": match["text"],
                "distance": match["distance"],
            }
        )
    return results
