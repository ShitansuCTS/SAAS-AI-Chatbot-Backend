import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.main import app


WIDGET_SETTINGS = {
    "primary_color": "#1A73E8",
    "position": "left",
    "header_title": "Chat with Acme",
    "welcome_message": "Welcome!",
    "starter_questions": ["What services do you offer?", "How can I contact your team?"],
    "input_placeholder": "Ask a question...",
    "show_disclaimer": False,
    "show_powered_by": True,
}


class WidgetEmbedTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)

    @patch("app.api.routes.widget.get_company_configuration")
    def test_public_widget_endpoint_returns_only_widget_settings(
        self,
        get_configuration,
    ):
        get_configuration.return_value = {
            "settings": {
                "widget": WIDGET_SETTINGS,
                "company_name": "Acme",
                "system_prompt": "Do not expose.",
                "support_email": "private@example.com",
                "logo_url": "https://example.com/logo.png",
                "agent_name": "Ava",
            }
        }

        response = self.client.get("/api/widget/configuration")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json(),
            {
                "widget": {
                    **WIDGET_SETTINGS,
                    "logo_url": "https://example.com/logo.png",
                    "agent_name": "Ava",
                }
            },
        )
        self.assertNotIn("system_prompt", response.json())
        self.assertNotIn("support_email", response.json())

    def test_chat_frame_exposes_history_and_new_chat_controls(self):
        response = self.client.get("/widget/frame")

        self.assertEqual(response.status_code, 200)
        self.assertIn('id="historyButton"', response.text)
        self.assertIn('id="historyPanel"', response.text)
        self.assertIn('id="historyBackdrop"', response.text)
        self.assertIn('id="newChatButton"', response.text)
        self.assertIn('id="closeChatButton"', response.text)
        self.assertIn('id="leadScreen"', response.text)
        self.assertIn('id="leadCloseChatButton"', response.text)
        self.assertIn('id="preChatLeadForm"', response.text)
        self.assertIn('id="chatInterface" hidden', response.text)
        self.assertIn('name="name"', response.text)
        self.assertIn('name="email"', response.text)
        self.assertIn('name="phone"', response.text)
        self.assertIn('name="consent"', response.text)
        self.assertIn("Start Chat", response.text)
        self.assertIn('window.parent.postMessage({ type: "company-chat-widget-close" }, "*")', response.text)
        self.assertIn("localStorage", response.text)
        self.assertIn("/api/chat", response.text)
        self.assertIn("/api/leads", response.text)
        self.assertIn("crushaders-widget-visitor:", response.text)
        self.assertIn("/api/leads/status?visitor_id=", response.text)
        self.assertIn("if (!question || loading || !leadSubmitted) return;", response.text)
        self.assertIn('localStorage.setItem(leadSubmittedStorageKey(), "true")', response.text)
        self.assertIn("chatInterface.hidden = false", response.text)
        self.assertIn("visitor_id: visitorId", response.text)

    def test_embed_script_uses_its_host_and_creates_iframe_widget(self):
        response = self.client.get("/static/widget/chat-widget.js")

        self.assertEqual(response.status_code, 200)
        self.assertIn("new URL(script.src).origin", response.text)
        self.assertIn("/widget/frame", response.text)
        self.assertIn("setLauncherLogo(msg.widget.logo_url)", response.text)
        self.assertIn('".cw-root{--cw-color:" + color + ";position:fixed;right:24px;bottom:24px;z-index:2147483000;font-family:system-ui,sans-serif;visibility:hidden}"', response.text)
        self.assertIn('root.style.setProperty("left", left ? offset : "auto", "important")', response.text)
        self.assertIn('root.style.setProperty("right", left ? "auto" : offset, "important")', response.text)
        self.assertIn('var offset = window.matchMedia("(max-width:480px)").matches ? "16px" : "24px"', response.text)
        self.assertIn("width:50px;height:50px", response.text)
        self.assertNotIn("localhost:8000", response.text)

    def test_widget_route_alias_serves_the_chat_frame(self):
        response = self.client.get("/widget?chatbot_id=crushaders-main")

        self.assertEqual(response.status_code, 200)
        self.assertIn('id="chatForm"', response.text)

    def test_frame_serves_widget_ui_with_existing_chat_and_lead_apis(self):
        frame = self.client.get("/widget/frame")

        self.assertEqual(frame.status_code, 200)
        self.assertIn("/api/widget/configuration", frame.text)
        self.assertIn("/api/chat", frame.text)
        self.assertIn("/api/leads", frame.text)
        self.assertIn('id="historyPanel"', frame.text)
        self.assertIn('id="newChatButton"', frame.text)
        self.assertNotIn("localhost:8000", frame.text)


if __name__ == "__main__":
    unittest.main()
