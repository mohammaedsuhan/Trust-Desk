"""Pydantic schemas for knowledge-base semantic search."""

from pydantic import BaseModel, ConfigDict


class SearchResultItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    chunk_id: str
    doc_id: str | None = None
    title: str | None = None
    audience: str | None = None
    version: str | None = None
    source_path: str | None = None
    chunk_index: int | None = None
    text: str
    distance: float


class SearchResponse(BaseModel):
    query: str
    count: int
    results: list[SearchResultItem]
