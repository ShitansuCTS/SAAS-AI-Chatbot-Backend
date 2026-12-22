import unittest
from datetime import datetime, timezone
from unittest.mock import patch
from uuid import UUID

from fastapi.testclient import TestClient

from app.main import app


class ChatRouteTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)

    @patch("app.api.routes.chat.has_submitted_lead", return_value=True)
    @patch("app.api.routes.chat.generate_rag_answer")
    def test_chat_generates_session_id_when_omitted(
        self,
        generate_rag_answer,
        has_submitted_lead,
    ):
        generate_rag_answer.return_value = {
            "answer": "Hello!",
            "show_lead_form": False,
            "suggested_questions": [],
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
        has_submitted_lead.assert_called_once_with(
            body["session_id"],
            visitor_id=None,
        )

    @patch("app.api.routes.chat.has_submitted_lead", return_value=True)
    @patch("app.api.routes.chat.generate_rag_answer")
    def test_chat_reuses_provided_session_id(
        self,
        generate_rag_answer,
        has_submitted_lead,
    ):
        generate_rag_answer.return_value = {
            "answer": "Welcome back!",
            "show_lead_form": False,
            "suggested_questions": [],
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
        has_submitted_lead.assert_called_once_with(
            "existing-session",
            visitor_id=None,
        )

    @patch("app.api.routes.chat.generate_rag_answer")
    @patch("app.api.routes.chat.has_submitted_lead", return_value=False)
    def test_chat_requires_lead_submission_for_visitor(
        self,
        has_submitted_lead,
        generate_rag_answer,
    ):
        response = self.client.post(
            "/api/chat",
            json={
                "question": "Hello",
                "session_id": "session-1",
                "visitor_id": "visitor-1",
            },
        )

        self.assertEqual(response.status_code, 403)
        has_submitted_lead.assert_called_once_with(
            "session-1",
            visitor_id="visitor-1",
        )
        generate_rag_answer.assert_not_called()

    @patch("app.api.routes.chat.has_submitted_lead", return_value=True)
    @patch("app.api.routes.chat.generate_rag_answer")
    def test_chat_uses_visitor_id_for_existing_lead(
        self,
        generate_rag_answer,
        has_submitted_lead,
    ):
        generate_rag_answer.return_value = {
            "answer": "Welcome back!",
            "show_lead_form": False,
            "suggested_questions": [],
        }

        response = self.client.post(
            "/api/chat",
            json={
                "question": "Hello",
                "session_id": "new-session",
                "visitor_id": "visitor-1",
            },
        )

        self.assertEqual(response.status_code, 200)
        has_submitted_lead.assert_called_once_with(
            "new-session",
            visitor_id="visitor-1",
        )
        generate_rag_answer.assert_called_once_with("Hello", "new-session")

    @patch("app.api.routes.chat.list_chat_sessions")
    def test_lists_chat_sessions_with_pagination(self, list_chat_sessions):
        created_at = datetime(2026, 12, 5, tzinfo=timezone.utc)
        list_chat_sessions.return_value = [{
            "session_id": "session-1",
            "title": "First question",
            "last_question": "Latest question",
            "last_answer": "Latest answer",
            "message_count": 2,
            "last_message_at": created_at,
        }]

        response = self.client.get("/api/chat/sessions?limit=10&offset=20")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()[0]["session_id"], "session-1")
        self.assertEqual(response.json()[0]["message_count"], 2)
        list_chat_sessions.assert_called_once_with(limit=10, offset=20)

    @patch("app.api.routes.chat.get_chat_session_messages")
    def test_gets_messages_for_a_session(self, get_chat_session_messages):
        created_at = datetime(2026, 12, 5, tzinfo=timezone.utc)
        get_chat_session_messages.return_value = [{
            "id": 12,
            "question": "What do you offer?",
            "answer": "We build chatbots.",
            "created_at": created_at,
        }]

        response = self.client.get("/api/chat/sessions/session-1")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["session_id"], "session-1")
        self.assertEqual(
            response.json()["messages"][0]["question"],
            "What do you offer?",
        )
        get_chat_session_messages.assert_called_once_with("session-1")

    @patch("app.api.routes.chat.get_chat_session_messages", return_value=[])
    def test_returns_not_found_for_unknown_session(self, get_messages):
        response = self.client.get("/api/chat/sessions/missing-session")

        self.assertEqual(response.status_code, 404)
        get_messages.assert_called_once_with("missing-session")

    def test_session_list_pagination_is_bounded(self):
        response = self.client.get("/api/chat/sessions?limit=101")

        self.assertEqual(response.status_code, 422)


if __name__ == "__main__":
    unittest.main()
