import json
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from app.services.chat import llm_services


class DynamicCompanyNamePromptTests(unittest.TestCase):
    def test_rag_flow_passes_saved_company_name_to_chat_prompts(self):
        with (
            patch(
                "app.services.chat.rag_service.get_company_configuration",
                return_value={
                    "settings": {
                        "company_name": "Acme Studio",
                        "agent_name": "Ava",
                        "system_prompt": "Be precise.",
                        "fallback_message": "We couldn't find {company_name} information.",
                        "support_email": "help@example.com",
                        "support_phone": "+1 555 0100",
                    }
                },
            ),
            patch(
                "app.services.chat.rag_service.get_chat_history",
                return_value=[],
            ),
            patch(
                "app.services.chat.rag_service.retrieve_context",
                return_value="Retrieved context",
            ),
            patch(
                "app.services.chat.rag_service.generate_answer",
                return_value="Answer",
            ) as generate_answer,
            patch(
                "app.services.chat.rag_service.get_lead_capture_status",
                return_value="not_shown",
            ),
            patch(
                "app.services.chat.rag_service.detect_lead_intent",
                return_value=False,
            ) as detect_lead_intent,
            patch("app.services.chat.rag_service.save_chat_message"),
        ):
            from app.services.chat.rag_service import generate_rag_answer

            result = generate_rag_answer("Question", "session-1")

        self.assertEqual(result["answer"], "Answer")
        generate_answer.assert_called_once_with(
            "Question",
            "Retrieved context",
            [],
            company_name="Acme Studio",
            agent_name="Ava",
            system_prompt="Be precise.",
        )
        detect_lead_intent.assert_called_once_with(
            "Question",
            [],
            company_name="Acme Studio",
            agent_name="Ava",
        )

    @patch("app.services.chat.llm_services.client")
    def test_answer_prompt_uses_saved_company_name(self, client):
        client.chat.completions.create.return_value = SimpleNamespace(
            choices=[
                SimpleNamespace(
                    message=SimpleNamespace(
                        content=json.dumps({
                            "answerable": True,
                            "answer": "Answer",
                        })
                    )
                )
            ]
        )

        answer = llm_services.generate_answer(
            "What do you do?",
            company_name="Acme Studio",
            agent_name="Ava",
            system_prompt="Be concise and friendly.",
        )

        prompt = client.chat.completions.create.call_args.kwargs[
            "messages"
        ][0]["content"]
        self.assertIn("Acme Studio", prompt)
        self.assertIn("Ava", prompt)
        self.assertIn("Be concise and friendly.", prompt)
        self.assertNotIn("Crushaders Tech", prompt)
        self.assertNotIn("sales@crushaderstech.com", prompt)
        self.assertNotIn("+91 9124613014", prompt)
        self.assertEqual(answer, "Answer")

    @patch("app.services.chat.llm_services.client")
    def test_answer_prompt_can_report_an_unanswerable_question(self, client):
        client.chat.completions.create.return_value = SimpleNamespace(
            choices=[
                SimpleNamespace(
                    message=SimpleNamespace(
                        content=json.dumps({
                            "answerable": False,
                            "answer": "",
                        })
                    )
                )
            ]
        )

        answer = llm_services.generate_answer(
            "What is not in the sources?",
            "Available context",
            company_name="Acme Studio",
            agent_name="Ava",
            system_prompt="",
        )

        self.assertIsNone(answer)
        client.chat.completions.create.assert_called_once()

    @patch("app.services.chat.llm_services.client")
    def test_lead_intent_prompt_uses_saved_company_name(self, client):
        client.chat.completions.create.return_value = SimpleNamespace(
            choices=[
                SimpleNamespace(
                    message=SimpleNamespace(
                        content=json.dumps({"is_potential_lead": False})
                    )
                )
            ]
        )

        llm_services.detect_lead_intent(
            "What do you do?",
            company_name="Acme Studio",
            agent_name="Ava",
        )

        prompt = client.chat.completions.create.call_args.kwargs[
            "messages"
        ][0]["content"]
        self.assertIn("Acme Studio", prompt)
        self.assertIn("Ava", prompt)
        self.assertNotIn("Crushaders Tech", prompt)

    @patch(
        "app.services.chat.llm_services.get_company_configuration",
        return_value={
            "settings": {
                "company_name": "Acme Studio",
                "agent_name": "Ava",
            }
        },
    )
    @patch("app.services.chat.llm_services.client")
    def test_lead_detail_prompt_fetches_company_name(
        self,
        client,
        get_company_configuration,
    ):
        client.chat.completions.create.return_value = SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content="{}"))]
        )

        llm_services.extract_lead_details("A conversation")

        prompt = client.chat.completions.create.call_args.kwargs[
            "messages"
        ][0]["content"]
        self.assertIn("Acme Studio", prompt)
        self.assertIn("Ava", prompt)
        get_company_configuration.assert_called_once_with()

    def test_greeting_with_empty_retrieval_is_answered_without_fallback(self):
        from app.services.chat import rag_service

        settings = {
            "company_name": "Acme Studio",
            "agent_name": "Ava",
            "system_prompt": "",
            "fallback_message": "I couldn't find that for {company_name}.",
            "support_email": "help@example.com",
            "support_phone": "+1 555 0100",
        }

        with (
            patch(
                "app.services.chat.rag_service.get_company_configuration",
                return_value={"settings": settings},
            ),
            patch(
                "app.services.chat.rag_service.get_chat_history",
                return_value=[],
            ),
            patch(
                "app.services.chat.rag_service.retrieve_context",
                return_value="",
            ),
            patch(
                "app.services.chat.rag_service.generate_answer",
                return_value="Hi! How can I help you today?",
            ) as generate,
            patch(
                "app.services.chat.rag_service.get_lead_capture_status",
                return_value="shown",
            ),
            patch("app.services.chat.rag_service.save_chat_message") as save,
        ):
            result = rag_service.generate_rag_answer("Question", "session-1")

        self.assertEqual(result["answer"], "Hi! How can I help you today?")
        generate.assert_called_once_with(
            "Question",
            "",
            [],
            company_name="Acme Studio",
            agent_name="Ava",
            system_prompt="",
        )
        save.assert_called_once_with(
            "session-1",
            "Question",
            "Hi! How can I help you today?",
        )

    def test_model_unanswerable_result_uses_configured_fallback(self):
        from app.services.chat import rag_service

        settings = {
            "company_name": "Acme Studio",
            "agent_name": "Ava",
            "system_prompt": "",
            "fallback_message": "Please contact {company_name}.",
            "support_email": None,
            "support_phone": None,
        }

        with (
            patch(
                "app.services.chat.rag_service.get_company_configuration",
                return_value={"settings": settings},
            ),
            patch(
                "app.services.chat.rag_service.get_chat_history",
                return_value=[],
            ),
            patch(
                "app.services.chat.rag_service.retrieve_context",
                return_value="Retrieved but insufficient context",
            ),
            patch(
                "app.services.chat.rag_service.generate_answer",
                return_value=None,
            ),
            patch(
                "app.services.chat.rag_service.get_lead_capture_status",
                return_value="shown",
            ),
            patch("app.services.chat.rag_service.save_chat_message"),
        ):
            result = rag_service.generate_rag_answer("Question", "session-1")

        self.assertEqual(result["answer"], "Please contact Acme Studio.")

    def test_unanswerable_question_without_retrieval_uses_fallback(self):
        from app.services.chat import rag_service

        settings = {
            "company_name": "Acme Studio",
            "agent_name": "Ava",
            "system_prompt": "",
            "fallback_message": "Please contact {company_name}.",
            "support_email": None,
            "support_phone": None,
        }

        with (
            patch(
                "app.services.chat.rag_service.get_company_configuration",
                return_value={"settings": settings},
            ),
            patch(
                "app.services.chat.rag_service.get_chat_history",
                return_value=[],
            ),
            patch(
                "app.services.chat.rag_service.retrieve_context",
                return_value="",
            ),
            patch(
                "app.services.chat.rag_service.generate_answer",
                return_value=None,
            ),
            patch(
                "app.services.chat.rag_service.get_lead_capture_status",
                return_value="shown",
            ),
            patch("app.services.chat.rag_service.save_chat_message"),
        ):
            result = rag_service.generate_rag_answer(
                "What is the company's unlisted service?",
                "session-1",
            )

        self.assertEqual(result["answer"], "Please contact Acme Studio.")


if __name__ == "__main__":
    unittest.main()
