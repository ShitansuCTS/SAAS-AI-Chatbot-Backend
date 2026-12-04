import socket
import unittest
from unittest.mock import Mock, patch

from fastapi.testclient import TestClient

from app.main import app
from app.services.sources.website_ingestion import fetch_page, validate_public_url


class WebsiteUrlSafetyTests(unittest.TestCase):
    def test_rejects_loopback_ip(self):
        with self.assertRaisesRegex(ValueError, "public IP"):
            validate_public_url("http://127.0.0.1/")

    @patch(
        "app.services.sources.website_ingestion.socket.getaddrinfo",
        return_value=[
            (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("10.0.0.8", 443))
        ],
    )
    def test_rejects_hostname_resolving_to_private_ip(self, getaddrinfo):
        with self.assertRaisesRegex(ValueError, "public IP"):
            validate_public_url("https://example.com/")
        getaddrinfo.assert_called_once()

    @patch("app.services.sources.website_ingestion.validate_public_url")
    def test_rejects_redirect_to_private_address(self, validate_url):
        def validate_target(url):
            if "127.0.0.1" in url:
                raise ValueError("Private and local website addresses are not allowed.")

        validate_url.side_effect = validate_target
        response = Mock()
        response.status_code = 302
        response.headers = {"Location": "http://127.0.0.1/admin"}
        session = Mock()
        session.get.return_value = response

        with self.assertRaisesRegex(ValueError, "Private and local"):
            fetch_page("https://example.com/", session)

        session.get.assert_called_once()
        response.close.assert_called_once()


class WebsiteRouteTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)

    @patch("app.api.routes.sources.websites.mark_source_ready")
    @patch("app.api.routes.sources.websites.store_document", return_value=4)
    @patch("app.api.routes.sources.websites.delete_source_documents")
    @patch(
        "app.api.routes.sources.websites.crawl_website",
        return_value=(
            [
                {
                    "url": "https://example.com/",
                    "title": "Example",
                    "content": "Company details",
                    "source_type": "website",
                }
            ],
            1,
        ),
    )
    @patch("app.api.routes.sources.websites.validate_public_url")
    @patch(
        "app.api.routes.sources.websites.begin_source_ingestion",
        return_value={"id": "source-123"},
    )
    def test_website_ingestion_registers_and_indexes_source(
        self,
        begin_source_ingestion,
        validate_public_url,
        crawl_website,
        delete_source_documents,
        store_document,
        mark_source_ready,
    ):
        mark_source_ready.return_value = {
            "id": "source-123",
            "name": "https://example.com/",
            "source_type": "website",
            "status": "ready",
            "chunks_stored": 4,
            "pages_crawled": 1,
            "pages_failed": 1,
            "error_message": None,
            "created_at": "2026-01-01T00:00:00Z",
            "updated_at": "2026-01-01T00:00:00Z",
        }

        response = self.client.post(
            "/api/admin/sources/websites",
            json={"url": "https://example.com", "max_pages": 3},
        )

        self.assertEqual(response.status_code, 201)
        body = response.json()
        self.assertEqual(body["source"]["status"], "ready")
        self.assertEqual(body["pages_crawled"], 1)
        self.assertEqual(body["pages_failed"], 1)
        self.assertEqual(body["chunks_stored"], 4)
        begin_source_ingestion.assert_called_once_with(
            name="https://example.com/",
            source_type="website",
            source_key="https://example.com/",
        )
        delete_source_documents.assert_called_once_with("source-123")
        self.assertEqual(
            store_document.call_args.args[0]["source_id"],
            "source-123",
        )
        mark_source_ready.assert_called_once_with(
            source_id="source-123",
            chunks_stored=4,
            pages_crawled=1,
            pages_failed=1,
        )

    @patch("app.api.routes.sources.websites.mark_source_failed")
    @patch(
        "app.api.routes.sources.websites.crawl_website",
        return_value=([], 1),
    )
    @patch("app.api.routes.sources.websites.validate_public_url")
    @patch(
        "app.api.routes.sources.websites.begin_source_ingestion",
        return_value={"id": "source-123"},
    )
    def test_website_with_no_readable_pages_is_marked_failed(
        self,
        begin_source_ingestion,
        validate_public_url,
        crawl_website,
        mark_source_failed,
    ):
        response = self.client.post(
            "/api/admin/sources/websites",
            json={"url": "https://example.com"},
        )

        self.assertEqual(response.status_code, 502)
        mark_source_failed.assert_called_once()

    def test_website_page_limit_is_bounded(self):
        response = self.client.post(
            "/api/admin/sources/websites",
            json={"url": "https://example.com", "max_pages": 21},
        )

        self.assertEqual(response.status_code, 422)


if __name__ == "__main__":
    unittest.main()
