"""Job discovery from user-supplied official RSS, Atom, or JSON feeds."""

import hashlib
import html
import ipaddress
import json
import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlsplit

import httpx

MAX_FEED_BYTES = 2_000_000


class DiscoveryError(ValueError):
    """Raised when a provided feed is unsafe or cannot be parsed."""


@dataclass(frozen=True)
class JobPosting:
    title: str
    company: str
    url: str
    description: str

    @property
    def raw_text(self) -> str:
        return f"{self.title}\nCompany: {self.company}\nSource: {self.url}\n\n{self.description}".strip()


class _TextExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []

    def handle_data(self, data: str) -> None:
        normalized = " ".join(data.split())
        if normalized:
            self.parts.append(normalized)


def _plain_text(value: str) -> str:
    parser = _TextExtractor()
    parser.feed(html.unescape(value))
    text = " ".join(parser.parts)
    return re.sub(r"\s+([,.;:!?])", r"\1", text)


def validate_feed_url(url: str) -> str:
    """Allow only public HTTPS feed endpoints explicitly supplied by the user."""
    parsed = urlsplit(url)
    if parsed.scheme.lower() != "https" or not parsed.hostname or parsed.username or parsed.password:
        raise DiscoveryError("Feed URL must be a public HTTPS URL without embedded credentials.")

    host = parsed.hostname.lower().rstrip(".")
    if host in {"localhost", "localhost.localdomain"} or host.endswith((".localhost", ".local")):
        raise DiscoveryError("Local feed URLs are not supported.")
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        address = None
    if address is not None and not address.is_global:
        raise DiscoveryError("Private or non-public feed addresses are not supported.")
    return url


def _local_name(tag: str) -> str:
    return tag.rsplit("}", 1)[-1].split(":")[-1].lower()


def _child_text(element: ET.Element, names: set[str]) -> str:
    for child in element.iter():
        if _local_name(child.tag) in names:
            if child.text and child.text.strip():
                return child.text.strip()
            for descendant in child.iter():
                if _local_name(descendant.tag) == "name" and descendant.text:
                    return descendant.text.strip()
    return ""


def _posting_from_xml(element: ET.Element, feed_url: str) -> JobPosting | None:
    title = _child_text(element, {"title"})
    link = ""
    for child in element:
        if _local_name(child.tag) == "link":
            link = child.attrib.get("href") or (child.text or "")
            if link.strip():
                break
    if not link:
        link = _child_text(element, {"url", "guid"})

    description = _child_text(
        element,
        {"content:encoded", "encoded", "content", "summary", "description", "content_text"},
    )
    company = _child_text(element, {"company", "hiringorganization", "author", "creator"})
    if not title or not link:
        return None

    resolved_url = urljoin(feed_url, link.strip())
    parsed_link = urlsplit(resolved_url)
    if parsed_link.scheme.lower() != "https" or not parsed_link.hostname:
        return None
    return JobPosting(
        title=title.strip(),
        company=company.strip() or "Unknown company",
        url=resolved_url,
        description=_plain_text(description),
    )


def _postings_from_json(data: object, feed_url: str) -> list[JobPosting]:
    if not isinstance(data, dict) or not isinstance(data.get("items"), list):
        raise DiscoveryError("JSON feed must contain an 'items' array.")
    postings = []
    for item in data["items"]:
        if not isinstance(item, dict):
            continue
        title = item.get("title")
        link = item.get("url") or item.get("external_url")
        if not isinstance(title, str) or not isinstance(link, str):
            continue
        resolved_url = urljoin(feed_url, link)
        parsed_link = urlsplit(resolved_url)
        if parsed_link.scheme.lower() != "https" or not parsed_link.hostname:
            continue
        author = item.get("author")
        company = author.get("name") if isinstance(author, dict) else author
        description = item.get("content_text") or item.get("content_html") or item.get("summary") or ""
        postings.append(
            JobPosting(
                title=title.strip(),
                company=str(company or "Unknown company").strip(),
                url=resolved_url,
                description=_plain_text(str(description)),
            )
        )
    return postings


def parse_official_feed(content: str, feed_url: str) -> list[JobPosting]:
    """Parse only the provided feed; this does not crawl linked job pages."""
    validate_feed_url(feed_url)
    if len(content.encode("utf-8")) > MAX_FEED_BYTES:
        raise DiscoveryError("Feed exceeds the 2 MB size limit.")
    try:
        data = json.loads(content)
    except json.JSONDecodeError:
        data = None
    if data is not None:
        postings = _postings_from_json(data, feed_url)
    else:
        try:
            root = ET.fromstring(content)
        except ET.ParseError as error:
            raise DiscoveryError("Feed is neither valid RSS/Atom XML nor JSON Feed.") from error
        entries = [
            element for element in root.iter()
            if _local_name(element.tag) in {"item", "entry"}
        ]
        postings = [
            posting
            for entry in entries
            if (posting := _posting_from_xml(entry, feed_url)) is not None
        ]
    return deduplicate_postings(postings)


def deduplicate_postings(postings: list[JobPosting]) -> list[JobPosting]:
    """Deduplicate identical company/title/text records and repeated links."""
    seen: set[tuple[str, ...]] = set()
    unique = []
    for posting in postings:
        key = (
            re.sub(r"\W+", " ", posting.company.casefold()).strip(),
            re.sub(r"\W+", " ", posting.title.casefold()).strip(),
            re.sub(r"\W+", " ", posting.description.casefold()).strip(),
            posting.url.casefold().rstrip("/"),
        )
        if key in seen:
            continue
        seen.add(key)
        unique.append(posting)
    return unique


def fetch_official_feed(url: str) -> list[JobPosting]:
    """Fetch one user-supplied feed endpoint, with no redirects or page crawling."""
    safe_url = validate_feed_url(url)
    try:
        response = httpx.get(
            safe_url,
            timeout=15.0,
            follow_redirects=False,
            headers={"User-Agent": "Career-Copilot/1.0 (user-supplied feed reader)"},
        )
    except httpx.HTTPError as error:
        raise DiscoveryError("Could not retrieve the provided feed.") from error
    if response.status_code < 200 or response.status_code >= 300:
        raise DiscoveryError(f"Feed request returned HTTP {response.status_code}; redirects are not followed.")
    if len(response.content) > MAX_FEED_BYTES:
        raise DiscoveryError("Feed exceeds the 2 MB size limit.")
    return parse_official_feed(response.text, safe_url)


def save_postings(postings: list[JobPosting], directory: str | Path) -> list[Path]:
    """Save postings as local text files, without overwriting existing job data."""
    target_dir = Path(directory)
    target_dir.mkdir(parents=True, exist_ok=True)
    saved = []
    for posting in postings:
        slug = re.sub(r"[^a-z0-9]+", "-", f"{posting.company}-{posting.title}".lower()).strip("-")
        digest = hashlib.sha256(posting.url.encode()).hexdigest()[:10]
        path = target_dir / f"{slug[:70] or 'job'}-{digest}.txt"
        if path.exists():
            continue
        path.write_text(posting.raw_text, encoding="utf-8")
        saved.append(path)
    return saved
