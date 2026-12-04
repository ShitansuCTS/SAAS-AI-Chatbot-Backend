import unittest
from unittest.mock import patch
from uuid import UUID

from fastapi.testclient import TestClient

from app.main import app


class ChatRouteTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)

    @patch("app.api.routes.chat.generate_rag_answer")
    def test_chat_generates_session_id_when_omitted(self, generate_rag_answer):
        generate_rag_answer.return_value = {
            "answer": "Hello!",
            "show_lead_form": False,
        }

        response = self.client.post(
            "/api/chat",
            json={"question": "Hello"},
        )

        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["answer"], "Hello!")
        self.assertFalse(body["show_lead_form"])
        self.assertEqual(str(UUID(body["session_id"])), body["session_id"])
        generate_rag_answer.assert_called_once_with(
            "Hello",
            body["session_id"],
        )

    @patch("app.api.routes.chat.generate_rag_answer")
    def test_chat_reuses_provided_session_id(self, generate_rag_answer):
        generate_rag_answer.return_value = {
            "answer": "Welcome back!",
            "show_lead_form": False,
        }

        response = self.client.post(
            "/api/chat",
            json={"question": "Hi again", "session_id": "existing-session"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["session_id"], "existing-session")
        generate_rag_answer.assert_called_once_with(
            "Hi again",
            "existing-session",
        )


if __name__ == "__main__":
    unittest.main()
