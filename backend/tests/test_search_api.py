"""Tests for GET /documents/search (route functions called directly).

Vector store uses temporary ChromaDB dirs; Ollama embedder is mocked.

Run from the repository root:

    PYTHONPATH=backend .venv\\Scripts\\python -m unittest discover -s backend/tests -v
"""

import tempfile
import unittest
from unittest import mock

from fastapi import HTTPException

from app.api.documents import search_documents
from app.retrieval.embeddings import (
    EmbeddingConnectionError,
    EmbeddedChunk,
    OllamaEmbedder,
)
from app.retrieval.vector_store import TrustDeskVectorStore
from app.services.retrieval_service import RetrievalError


def make_embedded(doc_id="KB-REFUND-001", index=0, text="refund text", dim=4):
    return EmbeddedChunk(
        doc_id=doc_id,
        title="Refund and Return Policy",
        audience="Support agents",
        version="2026.07",
        source_path="data/knowledge_base/refund_policy.md",
        chunk_index=index,
        text=text,
        embedding=tuple(float(i) for i in range(dim)),
    )


class SearchApiTestBase(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.store = TrustDeskVectorStore(
            persist_dir=self._tmp.name, collection_name="test_kb"
        )
        self.embedder = mock.Mock(spec=OllamaEmbedder)
        self.embedder.embed_text.return_value = [0.1, 0.2, 0.3, 0.4]

    def tearDown(self):
        self.store.close()
        self._tmp.cleanup()

    def call(self, q="refund policy", top_k=3):
        return search_documents(q=q, top_k=top_k, embedder=self.embedder, store=self.store)


class TestSearchSuccess(SearchApiTestBase):
    def test_returns_ranked_results_with_metadata(self):
        self.store.upsert_chunks(
            [
                make_embedded(index=0, text="refund window is 7 days"),
                make_embedded(doc_id="KB-SHIPPING-001", index=0, text="tracking info"),
            ]
        )
        response = self.call()
        self.assertEqual(response.query, "refund policy")
        self.assertEqual(response.count, 2)
        first = response.results[0]
        self.assertTrue(first.chunk_id.endswith("_chunk_0"))
        self.assertIn(first.doc_id, {"KB-REFUND-001", "KB-SHIPPING-001"})
        for item in response.results:
            self.assertIsNotNone(item.doc_id)
            self.assertIsNotNone(item.title)
            self.assertIsInstance(item.distance, float)
            self.assertTrue(item.text)

    def test_top_k_limits_results(self):
        self.store.upsert_chunks([make_embedded(index=i, text=f"t{i}") for i in range(5)])
        response = self.call(top_k=2)
        self.assertEqual(response.count, 2)

    def test_empty_collection_returns_empty_results(self):
        response = self.call()
        self.assertEqual(response.count, 0)
        self.assertEqual(response.results, [])

    def test_query_embedding_passed_to_store(self):
        self.embedder.embed_text.return_value = [9.0] * 4
        store_spy = mock.Mock(wraps=self.store)
        search_documents(
            q="x", top_k=1, embedder=self.embedder, store=store_spy
        )
        store_spy.query.assert_called_once_with([9.0] * 4, top_k=1)


class TestSearchValidation(SearchApiTestBase):
    def test_whitespace_query_rejected(self):
        with self.assertRaises(HTTPException) as ctx:
            self.call(q="   ")
        self.assertEqual(ctx.exception.status_code, 422)

    def test_empty_query_rejected(self):
        with self.assertRaises(HTTPException) as ctx:
            self.call(q="")
        self.assertEqual(ctx.exception.status_code, 422)

    def test_embedder_not_called_on_invalid_query(self):
        with self.assertRaises(HTTPException):
            self.call(q="  ")
        self.embedder.embed_text.assert_not_called()


class TestSearchFailures(SearchApiTestBase):
    def test_ollama_connection_failure(self):
        self.embedder.embed_text.side_effect = EmbeddingConnectionError("down")
        with self.assertRaises(HTTPException) as ctx:
            self.call()
        self.assertEqual(ctx.exception.status_code, 502)

    def test_vector_store_failure(self):
        self.store.upsert_chunks([make_embedded()])
        with mock.patch.object(
            self.store, "query", side_effect=RuntimeError("chroma broke")
        ):
            with self.assertRaises(HTTPException) as ctx:
                self.call()
        self.assertEqual(ctx.exception.status_code, 500)


class TestVectorStoreQuery(SearchApiTestBase):
    def test_top_k_zero_returns_empty(self):
        self.store.upsert_chunks([make_embedded()])
        self.assertEqual(self.store.query([0.1] * 4, top_k=0), [])

    def test_top_k_clamped_to_collection_size(self):
        self.store.upsert_chunks([make_embedded(index=i) for i in range(2)])
        results = self.store.query([0.1] * 4, top_k=50)
        self.assertEqual(len(results), 2)
        self.assertIn("distance", results[0])
        self.assertIn("chunk_id", results[0])


if __name__ == "__main__":
    unittest.main()
