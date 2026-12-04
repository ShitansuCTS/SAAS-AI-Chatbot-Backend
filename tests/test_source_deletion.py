import unittest
from unittest.mock import patch
from uuid import UUID

from fastapi.testclient import TestClient

from app.api.routes.sources.catalog import KnowledgeSourceBusyError
from app.main import app


SOURCE_ID = UUID("6cc1bd43-a48a-4c08-b31d-c67d54068cef")


class SourceDeletionRouteTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)

    @patch(
        "app.api.routes.sources.catalog.delete_knowledge_source_record",
        return_value=True,
    )
    @patch("app.api.routes.sources.catalog.delete_source_documents")
    @patch("app.api.routes.sources.catalog.begin_source_deletion")
    def test_deletes_source_vectors_and_registry_record(
        self,
        begin_source_deletion,
        delete_source_documents,
        delete_knowledge_source_record,
    ):
        begin_source_deletion.return_value = {"id": SOURCE_ID}

        response = self.client.delete(
            f"/api/admin/sources/{SOURCE_ID}"
        )

        self.assertEqual(response.status_code, 204)
        self.assertEqual(response.content, b"")
        delete_source_documents.assert_called_once_with(str(SOURCE_ID))
        delete_knowledge_source_record.assert_called_once_with(SOURCE_ID)

    @patch("app.api.routes.sources.catalog.delete_source_documents")
    @patch(
        "app.api.routes.sources.catalog.begin_source_deletion",
        return_value=None,
    )
    def test_returns_not_found_for_unknown_source(
        self,
        begin_source_deletion,
        delete_source_documents,
    ):
        response = self.client.delete(
            f"/api/admin/sources/{SOURCE_ID}"
        )

        self.assertEqual(response.status_code, 404)
        delete_source_documents.assert_not_called()

    @patch("app.api.routes.sources.catalog.delete_source_documents")
    @patch(
        "app.api.routes.sources.catalog.begin_source_deletion",
        side_effect=KnowledgeSourceBusyError("Source is processing."),
    )
    def test_rejects_deletion_while_source_is_processing(
        self,
        begin_source_deletion,
        delete_source_documents,
    ):
        response = self.client.delete(
            f"/api/admin/sources/{SOURCE_ID}"
        )

        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.json()["detail"], "Source is processing.")
        delete_source_documents.assert_not_called()

    @patch("app.api.routes.sources.catalog.mark_source_deletion_failed")
    @patch(
        "app.api.routes.sources.catalog.delete_source_documents",
        side_effect=RuntimeError("Qdrant unavailable"),
    )
    @patch(
        "app.api.routes.sources.catalog.begin_source_deletion",
        return_value={"id": SOURCE_ID},
    )
    def test_keeps_source_for_retry_if_vector_deletion_fails(
        self,
        begin_source_deletion,
        delete_source_documents,
        mark_source_deletion_failed,
    ):
        with self.assertLogs("app.api.routes.sources.catalog", level="ERROR"):
            response = self.client.delete(
                f"/api/admin/sources/{SOURCE_ID}"
            )

        self.assertEqual(response.status_code, 503)
        mark_source_deletion_failed.assert_called_once_with(
            SOURCE_ID,
            "Vector deletion failed. Retry deleting this source.",
        )


if __name__ == "__main__":
    unittest.main()
