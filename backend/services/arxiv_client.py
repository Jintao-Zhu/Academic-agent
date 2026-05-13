"""Small arXiv API client used by reference expansion import."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
import logging
import os
import re
import threading
import time
import xml.etree.ElementTree as ET

import httpx

from backend.services.reference_parser import normalize_arxiv_id

logger = logging.getLogger("structura.arxiv_client")


ATOM_NS = {
    "atom": "http://www.w3.org/2005/Atom",
    "arxiv": "http://arxiv.org/schemas/atom",
}


@dataclass
class ArxivPaperMetadata:
    arxiv_id: str
    title: str
    authors: list[str] = field(default_factory=list)
    summary: str | None = None
    published_at: datetime | None = None
    updated_at: datetime | None = None
    categories: list[str] = field(default_factory=list)
    abs_url: str | None = None
    pdf_url: str | None = None
    doi: str | None = None
    license: str | None = None
    source: str = "arxiv"

    @property
    def year(self) -> int | None:
        return self.published_at.year if self.published_at else None


class ArxivClient:
    """Official arXiv Atom API wrapper with timeout, retries, and rate limiting."""

    _lock = threading.Lock()
    _last_request_at = 0.0

    def __init__(
        self,
        base_url: str | None = None,
        min_interval_seconds: float | None = None,
        timeout_seconds: float | None = None,
        max_retries: int = 2,
        user_agent: str | None = None,
    ):
        self.base_url = base_url or os.getenv(
            "ARXIV_API_BASE_URL",
            "http://export.arxiv.org/api/query",
        )
        self.min_interval_seconds = (
            float(os.getenv("ARXIV_API_MIN_INTERVAL_SECONDS", "3"))
            if min_interval_seconds is None
            else min_interval_seconds
        )
        self.timeout_seconds = (
            float(os.getenv("ARXIV_API_TIMEOUT_SECONDS", "12"))
            if timeout_seconds is None
            else timeout_seconds
        )
        self.max_retries = max(0, max_retries)
        self.user_agent = user_agent or os.getenv(
            "ARXIV_API_USER_AGENT",
            "StructuraScholar/0.1 (Academic reference metadata importer)",
        )

    def get_by_id(self, arxiv_id: str) -> ArxivPaperMetadata | None:
        clean_id = normalize_arxiv_id(arxiv_id)
        if not clean_id:
            return None
        papers = self.search(id_list=[clean_id], max_results=1)
        return papers[0] if papers else None

    def search_by_title(self, title: str, max_results: int = 5) -> list[ArxivPaperMetadata]:
        title = (title or "").strip()
        if not title:
            return []
        return self.search(search_query=f'ti:"{title}"', max_results=max_results)

    def search(
        self,
        query: str | None = None,
        max_results: int = 10,
        id_list: list[str] | None = None,
        search_query: str | None = None,
    ) -> list[ArxivPaperMetadata]:
        params: dict[str, str | int] = {
            "start": 0,
            "max_results": max(1, min(int(max_results or 10), 100)),
        }
        effective_query = search_query or query
        if effective_query:
            params["search_query"] = effective_query
        if id_list:
            params["id_list"] = ",".join(normalize_arxiv_id(i) or i for i in id_list)

        if not params.get("search_query") and not params.get("id_list"):
            return []

        xml_text = self._request(params)
        if not xml_text:
            return []
        return parse_arxiv_atom(xml_text)

    def _request(self, params: dict) -> str | None:
        headers = {"User-Agent": self.user_agent}
        with ArxivClient._lock:
            elapsed = time.monotonic() - ArxivClient._last_request_at
            if self.min_interval_seconds > 0 and elapsed < self.min_interval_seconds:
                time.sleep(self.min_interval_seconds - elapsed)

            for attempt in range(self.max_retries + 1):
                try:
                    with httpx.Client(timeout=self.timeout_seconds, follow_redirects=True) as client:
                        response = client.get(self.base_url, params=params, headers=headers)

                    if response.status_code == 200:
                        ArxivClient._last_request_at = time.monotonic()
                        return response.text

                    if response.status_code == 429:
                        logger.warning("arXiv API rate limited params=%s", params)
                        return None

                    if response.status_code >= 500:
                        logger.warning(
                            "arXiv API transient status=%s attempt=%s params=%s",
                            response.status_code,
                            attempt + 1,
                            params,
                        )
                        if attempt < self.max_retries:
                            time.sleep(min(2 ** attempt, 6))
                            continue
                    response.raise_for_status()
                except Exception as exc:
                    logger.warning("arXiv API request failed attempt=%s error=%s", attempt + 1, exc)
                    if attempt >= self.max_retries:
                        return None
                    time.sleep(min(2 ** attempt, 6))
                finally:
                    ArxivClient._last_request_at = time.monotonic()
        return None


def _parse_datetime(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return parsed.replace(tzinfo=None)
    except ValueError:
        return None


def _clean_text(value: str | None) -> str:
    return re.sub(r"\s+", " ", value or "").strip()


def _id_from_entry(entry: ET.Element, fallback: str = "") -> str:
    raw = entry.findtext("atom:id", default=fallback, namespaces=ATOM_NS) or fallback
    raw = raw.rstrip("/")
    if "/abs/" in raw:
        raw = raw.rsplit("/abs/", 1)[-1]
    return normalize_arxiv_id(raw) or raw


def _entry_pdf_url(entry: ET.Element, arxiv_id: str) -> str:
    for link in entry.findall("atom:link", ATOM_NS):
        href = link.attrib.get("href")
        title = (link.attrib.get("title") or "").lower()
        mime = (link.attrib.get("type") or "").lower()
        if href and (title == "pdf" or "pdf" in mime):
            return href if href.endswith(".pdf") else f"{href}.pdf"
    return f"https://arxiv.org/pdf/{arxiv_id}.pdf"


def _entry_abs_url(entry: ET.Element, arxiv_id: str) -> str:
    entry_id = entry.findtext("atom:id", default="", namespaces=ATOM_NS) or ""
    if entry_id:
        return entry_id.replace("http://", "https://")
    return f"https://arxiv.org/abs/{arxiv_id}"


def _entry_license(entry: ET.Element) -> str | None:
    arxiv_license = entry.findtext("arxiv:license", default="", namespaces=ATOM_NS)
    if arxiv_license:
        return arxiv_license.strip()
    for link in entry.findall("atom:link", ATOM_NS):
        if (link.attrib.get("rel") or "").lower() == "license":
            return link.attrib.get("href")
    return None


def parse_arxiv_atom(xml_text: str) -> list[ArxivPaperMetadata]:
    """Parse arXiv Atom XML into stable metadata objects."""
    if not xml_text:
        return []
    root = ET.fromstring(xml_text)
    papers: list[ArxivPaperMetadata] = []
    for entry in root.findall("atom:entry", ATOM_NS):
        arxiv_id = _id_from_entry(entry)
        if not arxiv_id:
            continue

        authors = []
        for author in entry.findall("atom:author", ATOM_NS):
            name = _clean_text(author.findtext("atom:name", default="", namespaces=ATOM_NS))
            if name:
                authors.append(name)

        categories = []
        primary = entry.find("arxiv:primary_category", ATOM_NS)
        if primary is not None and primary.attrib.get("term"):
            categories.append(primary.attrib["term"])
        for category in entry.findall("atom:category", ATOM_NS):
            term = category.attrib.get("term")
            if term and term not in categories:
                categories.append(term)

        doi = entry.findtext("arxiv:doi", default="", namespaces=ATOM_NS) or None
        paper = ArxivPaperMetadata(
            arxiv_id=arxiv_id,
            title=_clean_text(entry.findtext("atom:title", default="", namespaces=ATOM_NS)),
            authors=authors,
            summary=_clean_text(entry.findtext("atom:summary", default="", namespaces=ATOM_NS)) or None,
            published_at=_parse_datetime(entry.findtext("atom:published", default="", namespaces=ATOM_NS)),
            updated_at=_parse_datetime(entry.findtext("atom:updated", default="", namespaces=ATOM_NS)),
            categories=categories,
            abs_url=_entry_abs_url(entry, arxiv_id),
            pdf_url=_entry_pdf_url(entry, arxiv_id),
            doi=doi.strip() if doi else None,
            license=_entry_license(entry),
        )
        papers.append(paper)
    return papers
