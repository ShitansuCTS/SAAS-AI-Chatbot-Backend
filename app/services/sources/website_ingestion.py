"""Safely crawl public websites and extract searchable page content."""

import ipaddress
import logging
import re
import socket
import time
from collections import deque
from urllib.parse import urldefrag, urljoin, urlsplit, urlunsplit

import requests
from bs4 import BeautifulSoup

logger = logging.getLogger(__name__)

MAX_PAGES = 20
DEFAULT_MAX_PAGES = 10
MAX_PAGE_BYTES = 2 * 1024 * 1024
MAX_LINKS_PER_PAGE = 500
MAX_QUEUED_URLS = 500
MAX_REDIRECTS = 5
MAX_CRAWL_SECONDS = 60
REQUEST_TIMEOUT = (4, 8)


def normalize_url(url: str) -> str:
    url, _ = urldefrag(url.strip())
    parsed = urlsplit(url)
    path = parsed.path.rstrip("/") or "/"

    return urlunsplit((
        parsed.scheme.lower(),
        parsed.netloc.lower(),
        path,
        parsed.query,
        "",
    ))


def validate_public_url(url: str) -> None:
    parsed = urlsplit(url)
    if parsed.scheme.lower() not in ("http", "https"):
        raise ValueError("Only HTTP and HTTPS website URLs are supported.")

    if not parsed.hostname or parsed.username or parsed.password:
        raise ValueError("The website URL is invalid.")

    hostname = parsed.hostname.rstrip(".").lower()
    if (
        hostname == "localhost"
        or hostname.endswith((".localhost", ".local", ".internal"))
    ):
        raise ValueError("Private and local website addresses are not allowed.")

    expected_port = 443 if parsed.scheme.lower() == "https" else 80
    try:
        port = parsed.port
    except ValueError as error:
        raise ValueError("The website URL contains an invalid port.") from error

    if port is not None and port != expected_port:
        raise ValueError("Only standard HTTP and HTTPS ports are allowed.")

    try:
        addresses = [ipaddress.ip_address(hostname)]
    except ValueError:
        try:
            resolved = socket.getaddrinfo(
                hostname,
                expected_port,
                type=socket.SOCK_STREAM,
            )
        except socket.gaierror as error:
            raise ValueError("The website host could not be resolved.") from error

        addresses = [
            ipaddress.ip_address(result[4][0].split("%", 1)[0])
            for result in resolved
        ]

    if not addresses or any(not address.is_global for address in addresses):
        raise ValueError("The website must resolve only to public IP addresses.")


def fetch_page(url: str, session: requests.Session) -> tuple[str, str]:
    original_hostname = urlsplit(url).hostname
    current_url = normalize_url(url)

    for redirect_count in range(MAX_REDIRECTS + 1):
        validate_public_url(current_url)
        response = session.get(
            current_url,
            headers={
                "User-Agent": "CompanyKnowledgeCrawler/1.0",
                "Accept": "text/html,application/xhtml+xml",
            },
            timeout=REQUEST_TIMEOUT,
            allow_redirects=False,
            stream=True,
        )

        try:
            if response.status_code in (301, 302, 303, 307, 308):
                location = response.headers.get("Location")
                if not location or redirect_count == MAX_REDIRECTS:
                    raise ValueError("The website returned an invalid redirect.")

                redirected_url = normalize_url(urljoin(current_url, location))
                validate_public_url(redirected_url)
                if urlsplit(redirected_url).hostname != original_hostname:
                    raise ValueError("Cross-host website redirects are not allowed.")

                current_url = redirected_url
                continue

            response.raise_for_status()

            content_type = response.headers.get("Content-Type", "").split(";", 1)[0]
            if content_type not in ("text/html", "application/xhtml+xml"):
                raise ValueError("The website returned a non-HTML page.")

            content_length = response.headers.get("Content-Length")
            if content_length and int(content_length) > MAX_PAGE_BYTES:
                raise ValueError("The website page exceeds the allowed size.")

            content = bytearray()
            for chunk in response.iter_content(chunk_size=64 * 1024):
                content.extend(chunk)
                if len(content) > MAX_PAGE_BYTES:
                    raise ValueError("The website page exceeds the allowed size.")

            return content.decode("utf-8", errors="replace"), current_url
        finally:
            response.close()

    raise ValueError("The website exceeded the redirect limit.")


def extract_links(html: str) -> list[str]:
    soup = BeautifulSoup(html, "html.parser")
    return [
        link["href"]
        for link in soup.find_all("a", href=True, limit=MAX_LINKS_PER_PAGE)
    ]


def filter_internal_links(base_url: str, links: list[str]) -> list[str]:
    base_hostname = urlsplit(base_url).hostname
    excluded_extensions = (
        ".jpg", ".jpeg", ".png", ".gif", ".webp", ".svg", ".pdf",
        ".zip", ".mp4", ".mp3", ".css", ".js", ".ico",
    )
    internal_links = []

    for link in links:
        full_url = urljoin(base_url, link)
        parsed_url = urlsplit(full_url)

        if (
            parsed_url.scheme.lower() in ("http", "https")
            and parsed_url.hostname == base_hostname
            and not parsed_url.username
            and not parsed_url.password
            and not parsed_url.path.lower().endswith(excluded_extensions)
        ):
            internal_links.append(normalize_url(full_url))

    return internal_links


def extract_text(html: str) -> str:
    soup = BeautifulSoup(html, "html.parser")
    for element in soup.find_all(("script", "style", "noscript")):
        element.decompose()
    return soup.get_text(separator=" ", strip=True)


def extract_title(html: str) -> str:
    soup = BeautifulSoup(html, "html.parser")
    return soup.title.get_text(strip=True) if soup.title else "Untitled Page"


def extract_contact_info(html: str) -> dict[str, list[str]]:
    soup = BeautifulSoup(html, "html.parser")
    emails = set()
    phone_numbers = set()

    for link in soup.find_all("a", href=True):
        href = link["href"].strip()
        if href.lower().startswith("mailto:"):
            email = href[7:].split("?", 1)[0].strip()
            if email:
                emails.add(email)
        elif href.lower().startswith("tel:"):
            phone = href[4:].strip()
            if phone:
                phone_numbers.add(phone)

    page_text = soup.get_text(" ", strip=True)
    emails.update(re.findall(
        r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}",
        page_text,
    ))
    phone_numbers.update(re.findall(
        r"(?<!\w)(?:\+?\d[\d\s().-]{7,}\d)(?!\w)",
        page_text,
    ))

    return {
        "emails": sorted(emails),
        "phone_numbers": sorted(phone_numbers),
    }


def clean_text(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def crawl_website(
    start_url: str,
    max_pages: int = DEFAULT_MAX_PAGES,
) -> tuple[list[dict], int]:
    if not 1 <= max_pages <= MAX_PAGES:
        raise ValueError(f"max_pages must be between 1 and {MAX_PAGES}.")

    start_url = normalize_url(start_url)
    validate_public_url(start_url)

    queue = deque([start_url])
    visited = set()
    pages_content = []
    failed_pages = 0
    started_at = time.monotonic()

    with requests.Session() as session:
        session.trust_env = False

        while (
            queue
            and len(visited) < max_pages
            and time.monotonic() - started_at < MAX_CRAWL_SECONDS
        ):
            current_url = normalize_url(queue.popleft())
            if current_url in visited:
                continue

            visited.add(current_url)
            try:
                html, final_url = fetch_page(current_url, session)
            except (requests.RequestException, ValueError) as error:
                failed_pages += 1
                logger.warning("Website page could not be crawled: %s", error)
                continue

            cleaned_text = clean_text(extract_text(html))
            if not cleaned_text:
                failed_pages += 1
                continue

            contact_info = extract_contact_info(html)
            contact_text = ""
            if contact_info["emails"] or contact_info["phone_numbers"]:
                contact_text = "\n\nCompany Contact Information:\n"
                if contact_info["emails"]:
                    contact_text += (
                        "Email Addresses: "
                        + ", ".join(contact_info["emails"])
                        + "\n"
                    )
                if contact_info["phone_numbers"]:
                    contact_text += (
                        "Phone Numbers: "
                        + ", ".join(contact_info["phone_numbers"])
                        + "\n"
                    )

            pages_content.append({
                "url": final_url,
                "title": extract_title(html),
                "content": cleaned_text + contact_text,
                "source_type": "website",
            })

            for link in filter_internal_links(final_url, extract_links(html)):
                if (
                    link not in visited
                    and link not in queue
                    and len(queue) < MAX_QUEUED_URLS
                ):
                    queue.append(link)

    return pages_content, failed_pages


if __name__ == "__main__":
    from app.vector_db.vector_store import store_document

    website_pages, failed_pages = crawl_website(
        "https://crushaderstech.com/",
        max_pages=DEFAULT_MAX_PAGES,
    )

    total_chunks = sum(store_document(page) for page in website_pages)

    print("Crawling completed.")
    print("Pages collected:", len(website_pages))
    print("Pages failed:", failed_pages)
    print("Total chunks stored:", total_chunks)
