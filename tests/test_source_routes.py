import unittest
from datetime import datetime, timezone
from unittest.mock import patch
from uuid import UUID

from fastapi.testclient import TestClient

from app.main import app


SOURCE_ID = UUID("6cc1bd43-a48a-4c08-b31d-c67d54068cef")


def source_record(status="ready"):
    now = datetime.now(timezone.utc)
    return {
        "id": SOURCE_ID,
        "name": "company.txt",
        "source_type": "txt",
        "status": status,
        "chunks_stored": 2 if status == "ready" else 0,
        "error_message": None,
        "created_at": now,
        "updated_at": now,
    }


class SourceRouteTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)

    @patch("app.api.routes.sources.documents.mark_source_ready")
    @patch("app.api.routes.sources.documents.store_document", return_value=2)
    @patch(
        "app.api.routes.sources.documents.begin_source_ingestion",
        return_value={"id": SOURCE_ID},
    )
    def test_document_upload_returns_registered_source(
        self,
        begin_source_ingestion,
        store_document,
        mark_source_ready,
    ):
        mark_source_ready.return_value = source_record()

        response = self.client.post(
            "/api/upload-document",
            files={"file": ("company.txt", b"Company information", "text/plain")},
        )

        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["source"]["id"], str(SOURCE_ID))
        self.assertEqual(body["source"]["status"], "ready")
        self.assertEqual(body["total_chunks_stored"], 2)
        begin_source_ingestion.assert_called_once_with(
            name="company.txt",
            source_type="txt",
            source_key="company.txt",
        )
        self.assertEqual(
            store_document.call_args.args[0]["source_id"],
            str(SOURCE_ID),
        )

    @patch("app.api.routes.sources.documents.mark_source_failed")
    @patch(
        "app.api.routes.sources.documents.begin_source_ingestion",
        return_value={"id": SOURCE_ID},
    )
    def test_unsupported_upload_marks_source_failed(
        self,
        begin_source_ingestion,
        mark_source_failed,
    ):
        response = self.client.post(
            "/api/upload-document",
            files={"file": ("company.docx", b"not supported")},
        )

        self.assertEqual(response.status_code, 400)
        mark_source_failed.assert_called_once_with(
            SOURCE_ID,
            "Only PDF and TXT files are supported.",
        )

    @patch(
        "app.api.routes.sources.catalog.list_knowledge_sources",
        return_value=[source_record()],
    )
    def test_source_list_returns_saved_source_records(self, list_sources):
        response = self.client.get("/api/admin/sources")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()[0]["id"], str(SOURCE_ID))
        self.assertEqual(response.json()[0]["status"], "ready")
        list_sources.assert_called_once_with()


if __name__ == "__main__":
    unittest.main()
