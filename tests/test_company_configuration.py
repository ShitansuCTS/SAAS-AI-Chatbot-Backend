import unittest
from datetime import datetime, timezone
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.main import app


class CompanyConfigurationRouteTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)

    @patch("app.api.routes.admin.get_company_configuration")
    def test_gets_current_company_configuration(self, get_configuration):
        get_configuration.return_value = {
            "settings": {
                "company_name": "Acme Studio",
                "logo_url": "https://example.com/logo.png",
                "agent_name": "Ava",
                "system_prompt": "Be concise.",
                "fallback_message": "I couldn't find that.",
                "support_email": "help@example.com",
                "support_phone": "+1 555 0100",
            },
            "updated_at": datetime(2026, 12, 5, tzinfo=timezone.utc),
        }

        response = self.client.get("/api/admin/company-configuration")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json()["settings"]["company_name"],
            "Acme Studio",
        )
        self.assertEqual(
            response.json()["settings"]["logo_url"],
            "https://example.com/logo.png",
        )
        self.assertEqual(response.json()["settings"]["agent_name"], "Ava")
        self.assertEqual(
            response.json()["settings"]["system_prompt"],
            "Be concise.",
        )
        self.assertEqual(
            response.json()["settings"]["fallback_message"],
            "I couldn't find that.",
        )
        self.assertEqual(
            response.json()["settings"]["support_email"],
            "help@example.com",
        )
        get_configuration.assert_called_once_with()

    @patch("app.api.routes.admin.update_company_configuration")
    def test_patches_company_name_after_trimming(self, update_configuration):
        update_configuration.return_value = {
            "settings": {
                "company_name": "Acme Studio",
                "logo_url": None,
                "agent_name": "Nova",
                "system_prompt": "",
            },
            "updated_at": datetime(2026, 12, 5, tzinfo=timezone.utc),
        }

        response = self.client.patch(
            "/api/admin/company-configuration",
            json={"settings": {"company_name": "  Acme Studio  "}},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json()["settings"]["company_name"],
            "Acme Studio",
        )
        update_configuration.assert_called_once_with({
            "company_name": "Acme Studio",
        })

    @patch("app.api.routes.admin.update_company_configuration")
    def test_patches_agent_name_and_system_prompt(
        self,
        update_configuration,
    ):
        update_configuration.return_value = {
            "settings": {
                "company_name": "Acme Studio",
                "logo_url": None,
                "agent_name": "Ava",
                "system_prompt": "Answer briefly.",
            },
            "updated_at": datetime(2026, 12, 5, tzinfo=timezone.utc),
        }

        response = self.client.patch(
            "/api/admin/company-configuration",
            json={
                "settings": {
                    "agent_name": " Ava ",
                    "system_prompt": " Answer briefly. ",
                }
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["settings"]["agent_name"], "Ava")
        self.assertEqual(
            response.json()["settings"]["system_prompt"],
            "Answer briefly.",
        )
        update_configuration.assert_called_once_with({
            "agent_name": "Ava",
            "system_prompt": "Answer briefly.",
        })

    @patch("app.api.routes.admin.update_company_configuration")
    def test_patches_dynamic_fallback_and_contact_details(
        self,
        update_configuration,
    ):
        update_configuration.return_value = {
            "settings": {
                "company_name": "Acme Studio",
                "fallback_message": "I could not find that.",
                "support_email": "help@example.com",
                "support_phone": None,
            },
            "updated_at": datetime(2026, 12, 5, tzinfo=timezone.utc),
        }

        response = self.client.patch(
            "/api/admin/company-configuration",
            json={
                "settings": {
                    "fallback_message": " I could not find that. ",
                    "support_email": " help@example.com ",
                    "support_phone": None,
                }
            },
        )

        self.assertEqual(response.status_code, 200)
        update_configuration.assert_called_once_with({
            "fallback_message": "I could not find that.",
            "support_email": "help@example.com",
            "support_phone": None,
        })

    @patch("app.api.routes.admin.update_company_configuration")
    def test_can_clear_logo_without_changing_company_name(
        self,
        update_configuration,
    ):
        update_configuration.return_value = {
            "settings": {
                "company_name": "Acme Studio",
                "logo_url": None,
            },
            "updated_at": datetime(2026, 12, 5, tzinfo=timezone.utc),
        }

        response = self.client.patch(
            "/api/admin/company-configuration",
            json={"settings": {"logo_url": None}},
        )

        self.assertEqual(response.status_code, 200)
        update_configuration.assert_called_once_with({"logo_url": None})

    def test_rejects_blank_company_name(self):
        response = self.client.patch(
            "/api/admin/company-configuration",
            json={"settings": {"company_name": "   "}},
        )

        self.assertEqual(response.status_code, 422)

    def test_rejects_empty_or_unknown_configuration_updates(self):
        empty_response = self.client.patch(
            "/api/admin/company-configuration",
            json={"settings": {}},
        )
        unknown_response = self.client.patch(
            "/api/admin/company-configuration",
            json={"settings": {"unknown_setting": True}},
        )

        self.assertEqual(empty_response.status_code, 422)
        self.assertEqual(unknown_response.status_code, 422)

    def test_rejects_blank_agent_name_and_oversized_prompt(self):
        blank_agent = self.client.patch(
            "/api/admin/company-configuration",
            json={"settings": {"agent_name": "  "}},
        )
        long_prompt = self.client.patch(
            "/api/admin/company-configuration",
            json={"settings": {"system_prompt": "x" * 12001}},
        )

        self.assertEqual(blank_agent.status_code, 422)
        self.assertEqual(long_prompt.status_code, 422)

    def test_rejects_invalid_fallback_and_support_email(self):
        blank_fallback = self.client.patch(
            "/api/admin/company-configuration",
            json={"settings": {"fallback_message": "   "}},
        )
        invalid_email = self.client.patch(
            "/api/admin/company-configuration",
            json={"settings": {"support_email": "not-an-email"}},
        )

        self.assertEqual(blank_fallback.status_code, 422)
        self.assertEqual(invalid_email.status_code, 422)


if __name__ == "__main__":
    unittest.main()
