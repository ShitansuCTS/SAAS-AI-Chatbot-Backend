import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from app.services.chat import rag_service


class RagServiceTests(unittest.TestCase):
    def setUp(self):
        self.original_index_ready = rag_service._text_index_ready
        rag_service._text_index_ready = False

    def tearDown(self):
        rag_service._text_index_ready = self.original_index_ready

    @patch("app.vector_db.vector_store.get_qdrant_client")
    def test_ensure_text_index_creates_missing_payload_index(
        self,
        get_qdrant_client,
    ):
        client = Mock()
        client.get_collection.return_value = SimpleNamespace(payload_schema={})
        get_qdrant_client.return_value = client

        rag_service.ensure_text_index()

        client.create_payload_index.assert_called_once()
        self.assertTrue(rag_service._text_index_ready)

    @patch("app.services.chat.rag_service.ensure_text_index")
    @patch("app.services.chat.rag_service.get_vector_store")
    @patch("app.vector_db.vector_store.get_qdrant_client")
    def test_retrieve_context_ensures_index_before_keyword_search(
        self,
        get_qdrant_client,
        get_vector_store,
        ensure_text_index,
    ):
        client = Mock()
        client.scroll.return_value = ([], None)
        get_qdrant_client.return_value = client

        vector_store = Mock()
        vector_store.similarity_search_with_score.return_value = []
        get_vector_store.return_value = vector_store

        ensure_text_index.side_effect = lambda: self.assertEqual(
            client.scroll.call_count,
            0,
        )

        result = rag_service.retrieve_context("company services")

        self.assertEqual(result, "")
        ensure_text_index.assert_called_once_with()
        client.scroll.assert_called_once()


if __name__ == "__main__":
    unittest.main()
