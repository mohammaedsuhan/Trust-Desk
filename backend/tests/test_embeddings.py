"""Tests for the Ollama embedding service (mocked HTTP; no server needed).

Run from the repository root:

    PYTHONPATH=backend .venv\\Scripts\\python -m unittest discover -s backend/tests -v
"""

import unittest
from unittest import mock

import httpx

from app.retrieval.chunking import DocumentChunk
from app.retrieval.embeddings import (
    EmbeddingConnectionError,
    EmbeddingDimensionError,
    EmbeddingHTTPError,
    EmbeddingResponseError,
    OllamaEmbedder,
)


def make_chunk(index: int = 0, doc_id: str = "KB-TEST-001") -> DocumentChunk:
    return DocumentChunk(
        doc_id=doc_id,
        title="Test Policy",
        audience="Support agents",
        version="2026.01",
        source_path="data/knowledge_base/test.md",
        chunk_index=index,
        text=f"chunk text {index}",
    )


def fake_response(embeddings, status_code=200):
    response = mock.Mock(spec=httpx.Response)
    response.status_code = status_code
    response.text = "error body" if status_code != 200 else ""
    response.json.return_value = {"embeddings": embeddings}
    return response


class TestEmbedChunks(unittest.TestCase):
    def test_single_chunk(self):
        embedder = OllamaEmbedder(base_url="http://test:11434", model="m")
        with mock.patch(
            "app.retrieval.embeddings.httpx.post",
            return_value=fake_response([[0.1] * 768]),
        ) as post:
            result = embedder.embed_chunks([make_chunk()])
        self.assertEqual(len(result), 1)
        self.assertEqual(len(result[0].embedding), 768)
        payload = post.call_args.kwargs["json"]
        self.assertEqual(payload["model"], "m")
        self.assertEqual(payload["input"], ["chunk text 0"])

    def test_batch_preserves_order_and_metadata(self):
        embedder = OllamaEmbedder(
            base_url="http://test:11434", model="m", expected_dimensions=3
        )
        chunks = [make_chunk(0), make_chunk(1, doc_id="KB-TEST-002")]
        with mock.patch(
            "app.retrieval.embeddings.httpx.post",
            return_value=fake_response([[1.0, 0.0, 0.0], [0.0, 1.0, 0.0]]),
        ):
            result = embedder.embed_chunks(chunks)
        self.assertEqual(len(result), 2)
        self.assertEqual(result[0].doc_id, "KB-TEST-001")
        self.assertEqual(result[0].chunk_index, 0)
        self.assertEqual(result[0].title, "Test Policy")
        self.assertEqual(result[0].audience, "Support agents")
        self.assertEqual(result[0].version, "2026.01")
        self.assertEqual(result[0].source_path, "data/knowledge_base/test.md")
        self.assertEqual(result[0].text, "chunk text 0")
        self.assertEqual(result[1].doc_id, "KB-TEST-002")
        self.assertEqual(result[1].embedding, (0.0, 1.0, 0.0))

    def test_empty_input_no_http_call(self):
        embedder = OllamaEmbedder()
        with mock.patch("app.retrieval.embeddings.httpx.post") as post:
            self.assertEqual(embedder.embed_chunks([]), [])
            self.assertEqual(embedder.embed_chunks(()), [])
        post.assert_not_called()

    def test_wrong_dimension_rejected(self):
        embedder = OllamaEmbedder(
            base_url="http://test:11434", model="m", expected_dimensions=768
        )
        with mock.patch(
            "app.retrieval.embeddings.httpx.post",
            return_value=fake_response([[0.1] * 384]),
        ):
            with self.assertRaises(EmbeddingDimensionError):
                embedder.embed_chunks([make_chunk()])

    def test_connection_failure(self):
        embedder = OllamaEmbedder()
        with mock.patch(
            "app.retrieval.embeddings.httpx.post",
            side_effect=httpx.ConnectError("refused"),
        ):
            with self.assertRaises(EmbeddingConnectionError):
                embedder.embed_chunks([make_chunk()])

    def test_http_error(self):
        embedder = OllamaEmbedder()
        with mock.patch(
            "app.retrieval.embeddings.httpx.post",
            return_value=fake_response(None, status_code=500),
        ):
            with self.assertRaises(EmbeddingHTTPError):
                embedder.embed_chunks([make_chunk()])

    def test_malformed_response(self):
        embedder = OllamaEmbedder()
        bad = mock.Mock(spec=httpx.Response)
        bad.status_code = 200
        bad.json.side_effect = ValueError("not json")
        with mock.patch("app.retrieval.embeddings.httpx.post", return_value=bad):
            with self.assertRaises(EmbeddingResponseError):
                embedder.embed_chunks([make_chunk()])

        missing = fake_response({"no_embeddings": []})
        missing.json.return_value = {"unexpected": "shape"}
        with mock.patch("app.retrieval.embeddings.httpx.post", return_value=missing):
            with self.assertRaises(EmbeddingResponseError):
                embedder.embed_chunks([make_chunk()])

    def test_count_mismatch_rejected(self):
        embedder = OllamaEmbedder(expected_dimensions=2)
        with mock.patch(
            "app.retrieval.embeddings.httpx.post",
            return_value=fake_response([[1.0, 2.0]]),
        ):
            with self.assertRaises(EmbeddingResponseError):
                embedder.embed_chunks([make_chunk(0), make_chunk(1)])

    def test_embed_text(self):
        embedder = OllamaEmbedder(expected_dimensions=2)
        with mock.patch(
            "app.retrieval.embeddings.httpx.post",
            return_value=fake_response([[0.5, 0.5]]),
        ):
            vector = embedder.embed_text("refund policy?")
        self.assertEqual(vector, [0.5, 0.5])


if __name__ == "__main__":
    unittest.main()
