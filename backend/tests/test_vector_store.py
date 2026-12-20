"""Tests for the ChromaDB vector store (temporary persistence dirs).

Run from the repository root:

    PYTHONPATH=backend .venv\\Scripts\\python -m unittest discover -s backend/tests -v
"""

import tempfile
import unittest
from pathlib import Path

from app.retrieval.embeddings import EmbeddedChunk
from app.retrieval.vector_store import TrustDeskVectorStore, chunk_storage_id


def make_chunk(doc_id="KB-TEST-001", index=0, text="hello", dim=4, version="1"):
    return EmbeddedChunk(
        doc_id=doc_id,
        title="Test Policy",
        audience="Support",
        version=version,
        source_path="data/knowledge_base/test.md",
        chunk_index=index,
        text=text,
        embedding=tuple(float(i) for i in range(dim)),
    )


class VectorStoreTestBase(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.persist_dir = self._tmp.name
        self.store = TrustDeskVectorStore(
            persist_dir=self.persist_dir, collection_name="test_collection"
        )

    def tearDown(self):
        self.store.close()
        self._tmp.cleanup()


class TestUpsert(VectorStoreTestBase):
    def test_add_single_chunk(self):
        self.assertEqual(self.store.upsert_chunks([make_chunk()]), 1)
        self.assertEqual(self.store.count(), 1)

    def test_add_multiple_chunks(self):
        chunks = [make_chunk(index=i, text=f"text {i}") for i in range(3)]
        self.assertEqual(self.store.upsert_chunks(chunks), 3)
        self.assertEqual(self.store.count(), 3)

    def test_metadata_and_document_preserved(self):
        self.store.upsert_chunks([make_chunk(text="policy body")])
        stored = self.store.get_chunk("KB-TEST-001_chunk_0")
        self.assertIsNotNone(stored)
        self.assertEqual(stored["document"], "policy body")
        self.assertEqual(stored["metadata"]["doc_id"], "KB-TEST-001")
        self.assertEqual(stored["metadata"]["title"], "Test Policy")
        self.assertEqual(stored["metadata"]["audience"], "Support")
        self.assertEqual(stored["metadata"]["version"], "1")
        self.assertEqual(stored["metadata"]["source_path"], "data/knowledge_base/test.md")
        self.assertEqual(stored["metadata"]["chunk_index"], 0)
        self.assertEqual(len(stored["embedding"]), 4)

    def test_stable_chunk_ids(self):
        chunk = make_chunk(doc_id="KB-REFUND-001", index=2)
        self.assertEqual(chunk_storage_id(chunk), "KB-REFUND-001_chunk_2")
        self.store.upsert_chunks([chunk])
        self.assertIn("KB-REFUND-001_chunk_2", self.store.list_chunk_ids())

    def test_repeated_upsert_no_duplicates(self):
        chunk = make_chunk()
        self.store.upsert_chunks([chunk])
        self.store.upsert_chunks([chunk])
        self.store.upsert_chunks([chunk])
        self.assertEqual(self.store.count(), 1)

    def test_upsert_updates_existing(self):
        self.store.upsert_chunks([make_chunk(text="old text", version="1")])
        self.store.upsert_chunks([make_chunk(text="new text", version="2")])
        self.assertEqual(self.store.count(), 1)
        stored = self.store.get_chunk("KB-TEST-001_chunk_0")
        self.assertEqual(stored["document"], "new text")
        self.assertEqual(stored["metadata"]["version"], "2")

    def test_persistence_after_reopen(self):
        self.store.upsert_chunks([make_chunk(index=i) for i in range(3)])
        self.store.close()
        reopened = TrustDeskVectorStore(
            persist_dir=self.persist_dir, collection_name="test_collection"
        )
        try:
            self.assertEqual(reopened.count(), 3)
            self.assertEqual(len(reopened.list_chunk_ids()), 3)
        finally:
            reopened.close()

    def test_empty_input(self):
        self.assertEqual(self.store.upsert_chunks([]), 0)
        self.assertEqual(self.store.count(), 0)

    def test_collection_count(self):
        self.store.upsert_chunks([make_chunk(index=i) for i in range(5)])
        self.assertEqual(self.store.count(), 5)

    def test_does_not_touch_other_collections(self):
        other = TrustDeskVectorStore(
            persist_dir=self.persist_dir, collection_name="other_collection"
        )
        try:
            other.upsert_chunks([make_chunk(doc_id="KB-OTHER-001")])
            self.assertEqual(self.store.count(), 0)
            self.assertEqual(other.count(), 1)
        finally:
            other.close()


if __name__ == "__main__":
    unittest.main()
