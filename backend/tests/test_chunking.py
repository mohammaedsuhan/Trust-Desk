"""Tests for retrieval chunking.

Run from the repository root:

    PYTHONPATH=backend .venv\\Scripts\\python -m unittest discover -s backend/tests -v
"""

import unittest

from app.models import KnowledgeDocument
from app.retrieval.chunking import (
    DEFAULT_CHUNK_SIZE,
    DEFAULT_OVERLAP,
    chunk_document,
    chunk_text,
)


def make_document(content: str, **overrides) -> KnowledgeDocument:
    values = {
        "doc_id": "KB-TEST-001",
        "title": "Test Policy",
        "source_path": "data/knowledge_base/test_policy.md",
        "content": content,
        "version": "2026.01",
        "audience": "Customer support agents",
    }
    values.update(overrides)
    return KnowledgeDocument(**values)


class TestChunkText(unittest.TestCase):
    def test_short_document_one_chunk(self):
        text = "Short policy text."
        self.assertEqual(chunk_text(text), [text])

    def test_empty_content(self):
        self.assertEqual(chunk_text(""), [])
        self.assertEqual(chunk_text("   \n\n  "), [])

    def test_long_document_multiple_chunks(self):
        paragraph = "word " * 100  # ~500 chars
        text = "\n\n".join([paragraph] * 6)  # ~3000 chars
        chunks = chunk_text(text, chunk_size=800, overlap=150)
        self.assertGreater(len(chunks), 1)
        self.assertTrue(all(c for c in chunks))

    def test_overlap_between_chunks(self):
        text = ("abcdefgh " * 200).strip()  # ~1800 chars, single "paragraph"
        chunks = chunk_text(text, chunk_size=400, overlap=100)
        self.assertGreater(len(chunks), 1)
        # The tail of chunk N should appear at the start of chunk N+1.
        for earlier, later in zip(chunks, chunks[1:]):
            overlap_text = earlier[-100:]
            self.assertTrue(later.startswith(overlap_text))

    def test_no_empty_chunks(self):
        text = "para one.\n\n" + ("x" * 2000)
        chunks = chunk_text(text, chunk_size=800, overlap=150)
        self.assertTrue(chunks)
        self.assertTrue(all(chunk.strip() for chunk in chunks))

    def test_chunk_indexes_sequential(self):
        text = "\n\n".join(["paragraph number %d with some text" % i for i in range(200)])
        document = make_document(text)
        chunks = chunk_document(document)
        self.assertEqual([c.chunk_index for c in chunks], list(range(len(chunks))))

    def test_invalid_configuration_rejected(self):
        with self.assertRaises(ValueError):
            chunk_text("text", chunk_size=0)
        with self.assertRaises(ValueError):
            chunk_text("text", chunk_size=100, overlap=100)
        with self.assertRaises(ValueError):
            chunk_text("text", chunk_size=100, overlap=150)
        with self.assertRaises(ValueError):
            chunk_text("text", chunk_size=100, overlap=-1)


class TestChunkDocument(unittest.TestCase):
    def test_metadata_preserved(self):
        document = make_document(
            "short content",
            doc_id="KB-REFUND-001",
            title="Refund and Return Policy",
            audience="Support agents",
            version="2026.07",
            source_path="data/knowledge_base/refund_policy.md",
        )
        chunks = chunk_document(document)
        self.assertEqual(len(chunks), 1)
        chunk = chunks[0]
        self.assertEqual(chunk.doc_id, "KB-REFUND-001")
        self.assertEqual(chunk.title, "Refund and Return Policy")
        self.assertEqual(chunk.audience, "Support agents")
        self.assertEqual(chunk.version, "2026.07")
        self.assertEqual(chunk.source_path, "data/knowledge_base/refund_policy.md")
        self.assertEqual(chunk.text, "short content")

    def test_empty_document_content_no_chunks(self):
        self.assertEqual(chunk_document(make_document("")), [])

    def test_defaults(self):
        self.assertEqual(DEFAULT_CHUNK_SIZE, 800)
        self.assertEqual(DEFAULT_OVERLAP, 150)


if __name__ == "__main__":
    unittest.main()
