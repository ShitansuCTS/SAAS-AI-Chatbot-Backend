import unittest
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient

from app.main import app
from app.memory.chat_memory import initialize_leads_table, save_lead


class PreChatLeadCaptureTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)

    @patch("app.api.routes.leads.has_submitted_lead", return_value=True)
    def test_lead_status_checks_visitor_id(self, has_submitted_lead):
        response = self.client.get(
            "/api/leads/status",
            params={"visitor_id": "visitor-1"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"has_submitted_lead": True})
        has_submitted_lead.assert_called_once_with(visitor_id="visitor-1")

    def test_lead_status_requires_visitor_id(self):
        response = self.client.get("/api/leads/status")

        self.assertEqual(response.status_code, 422)

    @patch("app.api.routes.leads.save_lead", return_value=17)
    def test_lead_submission_saves_visitor_id(self, save_lead_mock):
        response = self.client.post(
            "/api/leads",
            json={
                "session_id": "session-1",
                "visitor_id": "visitor-1",
                "name": "Jamie Doe",
                "email": "jamie@example.com",
                "consent": True,
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["lead_id"], 17)
        save_lead_mock.assert_called_once_with(
            session_id="session-1",
            name="Jamie Doe",
            email="jamie@example.com",
            phone=None,
            consent=True,
            visitor_id="visitor-1",
        )

    @patch("app.api.routes.leads.save_lead", return_value=18)
    def test_lead_submission_remains_compatible_without_visitor_id(
        self,
        save_lead_mock,
    ):
        response = self.client.post(
            "/api/leads",
            json={
                "session_id": "legacy-session",
                "name": "Jamie Doe",
                "phone": "+15550100",
                "consent": True,
            },
        )

        self.assertEqual(response.status_code, 200)
        save_lead_mock.assert_called_once_with(
            session_id="legacy-session",
            name="Jamie Doe",
            email=None,
            phone="+15550100",
            consent=True,
            visitor_id=None,
        )

    @patch("app.memory.chat_memory.get_db_connection")
    def test_lead_table_migration_adds_nullable_visitor_id_and_index(
        self,
        get_db_connection,
    ):
        connection = MagicMock()
        get_db_connection.return_value.__enter__.return_value = connection

        initialize_leads_table()

        statements = [
            call.args[0]
            for call in connection.cursor.return_value.__enter__.return_value.execute.call_args_list
        ]
        migration_statements = "\n".join(statements)
        self.assertIn(
            "ADD COLUMN IF NOT EXISTS visitor_id VARCHAR(255)",
            migration_statements,
        )
        self.assertIn("CREATE UNIQUE INDEX IF NOT EXISTS idx_leads_visitor_id_unique", migration_statements)
        self.assertIn("WHERE visitor_id IS NOT NULL", migration_statements)
        self.assertNotIn("DROP TABLE", migration_statements)
        self.assertNotIn("TRUNCATE", migration_statements)

    @patch("app.memory.chat_memory.get_db_connection")
    def test_saves_lead_with_visitor_upsert(self, get_db_connection):
        connection = MagicMock()
        cursor = connection.cursor.return_value.__enter__.return_value
        cursor.fetchone.return_value = (23,)
        get_db_connection.return_value.__enter__.return_value = connection

        lead_id = save_lead(
            session_id="session-2",
            visitor_id="visitor-1",
            name="Jamie Doe",
            email="jamie@example.com",
            consent=True,
        )

        self.assertEqual(lead_id, 23)
        statement = cursor.execute.call_args.args[0]
        self.assertIn("ON CONFLICT (visitor_id)", statement)
        self.assertIn("session_id = EXCLUDED.session_id", statement)
        self.assertIn(
            ("session-2", "visitor-1", "Jamie Doe", "jamie@example.com", None, True),
            cursor.execute.call_args.args,
        )


if __name__ == "__main__":
    unittest.main()
