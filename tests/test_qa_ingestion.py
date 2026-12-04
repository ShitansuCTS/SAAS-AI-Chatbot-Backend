import unittest
from unittest.mock import patch

from app.services.sources.qa_ingestion import ingest_question_answer


class QuestionAnswerIngestionTests(unittest.TestCase):
    @patch("app.services.sources.qa_ingestion.store_document", return_value=1)
    def test_stores_question_and_answer_as_a_knowledge_document(
        self,
        store_document,
    ):
        chunks_stored = ingest_question_answer(
            question="What services do you offer?",
            answer="We build websites and AI chatbots.",
            source_id="source-123",
        )

        self.assertEqual(chunks_stored, 1)
        store_document.assert_called_once_with({
            "filename": "manual-qa-source-123",
            "title": "What services do you offer?",
            "content": (
                "Question: What services do you offer?\n\n"
                "Answer: We build websites and AI chatbots."
            ),
            "source_type": "qa",
            "source_id": "source-123",
        })


if __name__ == "__main__":
    unittest.main()
