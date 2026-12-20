"""Knowledge-document endpoints: semantic search."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query

from app.retrieval.embeddings import EmbeddingError, OllamaEmbedder
from app.retrieval.vector_store import TrustDeskVectorStore
from app.schemas.search import SearchResponse, SearchResultItem
from app.services import retrieval_service
from app.services.retrieval_service import (
    RetrievalError,
    get_embedder,
    get_vector_store,
)

router = APIRouter(prefix="/documents", tags=["documents"])


@router.get("/search", response_model=SearchResponse)
def search_documents(
    q: Annotated[str, Query(min_length=1, max_length=1000)],
    top_k: Annotated[int, Query(ge=1, le=50)] = 3,
    embedder: OllamaEmbedder = Depends(get_embedder),
    store: TrustDeskVectorStore = Depends(get_vector_store),
) -> SearchResponse:
    """Semantic search over indexed knowledge-base chunks."""
    if not q.strip():
        raise HTTPException(status_code=422, detail="Query must not be empty")
    try:
        results = retrieval_service.search_knowledge(
            q.strip(), top_k, embedder=embedder, store=store
        )
    except EmbeddingError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    except RetrievalError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    return SearchResponse(
        query=q.strip(),
        count=len(results),
        results=[SearchResultItem(**item) for item in results],
    )
