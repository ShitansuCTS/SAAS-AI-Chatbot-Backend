import unittest
from datetime import datetime, timezone
from unittest.mock import patch
from uuid import UUID

from fastapi.testclient import TestClient

from app.memory.knowledge_sources import KnowledgeSourceBusyError
from app.main import app


SOURCE_ID = UUID("6cc1bd43-a48a-4c08-b31d-c67d54068cef")


def source_record():
    now = datetime.now(timezone.utc)
    return {
        "id": SOURCE_ID,
        "name": "What services do you offer?",
        "source_type": "qa",
        "status": "ready",
        "chunks_stored": 1,
        "pages_crawled": 0,
        "pages_failed": 0,
        "error_message": None,
        "created_at": now,
        "updated_at": now,
    }


class QuestionAnswerRouteTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)

    @patch("app.api.routes.sources.qa.mark_source_ready")
    @patch(
        "app.api.routes.sources.qa.ingest_question_answer",
        return_value=1,
    )
    @patch("app.api.routes.sources.qa.begin_source_ingestion")
    def test_adds_and_registers_manual_question_answer(
        self,
        begin_source_ingestion,
        ingest_question_answer,
        mark_source_ready,
    ):
        begin_source_ingestion.return_value = {"id": SOURCE_ID}
        mark_source_ready.return_value = source_record()

        response = self.client.post(
            "/api/admin/sources/qa",
            json={
                "question": " What services do you offer? ",
                "answer": " We build websites and AI chatbots. ",
            },
        )

        self.assertEqual(response.status_code, 201)
        body = response.json()
        self.assertEqual(body["source"]["source_type"], "qa")
        self.assertEqual(body["source"]["status"], "ready")
        self.assertEqual(body["chunks_stored"], 1)
        source_args = begin_source_ingestion.call_args.kwargs
        self.assertEqual(source_args["name"], "What services do you offer?")
        self.assertEqual(source_args["source_type"], "qa")
        self.assertTrue(source_args["source_key"].startswith("manual-qa:"))
        ingest_question_answer.assert_called_once_with(
            question="What services do you offer?",
            answer="We build websites and AI chatbots.",
            source_id=str(SOURCE_ID),
        )

    def test_rejects_blank_question_or_answer(self):
        response = self.client.post(
            "/api/admin/sources/qa",
            json={"question": "   ", "answer": "An answer"},
        )

        self.assertEqual(response.status_code, 422)

    @patch(
        "app.api.routes.sources.qa.begin_source_ingestion",
        side_effect=KnowledgeSourceBusyError("This source is being deleted."),
    )
    def test_rejects_ingestion_while_source_is_being_deleted(
        self,
        begin_source_ingestion,
    ):
        response = self.client.post(
            "/api/admin/sources/qa",
            json={"question": "A question?", "answer": "An answer."},
        )

        self.assertEqual(response.status_code, 409)
        self.assertEqual(
            response.json()["detail"],
            "This source is being deleted.",
        )

    @patch("app.api.routes.sources.qa.mark_source_failed")
    @patch("app.api.routes.sources.qa.delete_source_documents")
    @patch(
        "app.api.routes.sources.qa.ingest_question_answer",
        side_effect=RuntimeError("Qdrant unavailable"),
    )
    @patch(
        "app.api.routes.sources.qa.begin_source_ingestion",
        return_value={"id": SOURCE_ID},
    )
    def test_marks_source_failed_when_indexing_fails(
        self,
        begin_source_ingestion,
        ingest_question_answer,
        delete_source_documents,
        mark_source_failed,
    ):
        with self.assertLogs("app.api.routes.sources.qa", level="ERROR"):
            response = self.client.post(
                "/api/admin/sources/qa",
                json={"question": "A question?", "answer": "An answer."},
            )

        self.assertEqual(response.status_code, 500)
        mark_source_failed.assert_called_once_with(
            SOURCE_ID,
            "Question and answer processing failed. Check the backend logs.",
        )
        delete_source_documents.assert_called_once_with(str(SOURCE_ID))


if __name__ == "__main__":
    unittest.main()
