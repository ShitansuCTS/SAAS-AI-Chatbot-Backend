import unittest
from datetime import datetime, timezone
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.main import app


class AdminLeadsRouteTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)

    @patch("app.api.routes.leads.list_leads")
    def test_lists_leads_with_requested_pagination(self, list_leads):
        created_at = datetime(2026, 12, 7, tzinfo=timezone.utc)
        list_leads.return_value = [{
            "name": "Jane Doe",
            "email": "jane@example.com",
            "phone": "+15550100",
            "session_id": "session-123",
            "consent": True,
            "status": "new",
            "created_at": created_at,
        }]

        response = self.client.get(
            "/api/admin/leads?limit=10&offset=20"
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), [{
            "name": "Jane Doe",
            "email": "jane@example.com",
            "phone": "+15550100",
            "session_id": "session-123",
            "consent": True,
            "status": "new",
            "created_at": "2026-12-07T00:00:00Z",
        }])
        list_leads.assert_called_once_with(limit=10, offset=20)

    @patch("app.api.routes.leads.list_leads")
    def test_uses_default_pagination(self, list_leads):
        list_leads.return_value = []

        response = self.client.get("/api/admin/leads")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), [])
        list_leads.assert_called_once_with(limit=50, offset=0)

    def test_rejects_out_of_range_limit_and_negative_offset(self):
        too_large = self.client.get("/api/admin/leads?limit=101")
        negative_offset = self.client.get("/api/admin/leads?offset=-1")

        self.assertEqual(too_large.status_code, 422)
        self.assertEqual(negative_offset.status_code, 422)


if __name__ == "__main__":
    unittest.main()
