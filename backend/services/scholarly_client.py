"""Open scholarly metadata clients used by reference expansion import."""
from __future__ import annotations

from datetime import datetime
import logging
import os
import re
from typing import Any
from urllib.parse import quote

import httpx

from backend.services.arxiv_client import ArxivPaperMetadata

logger = logging.getLogger("structura.scholarly_client")


def _clean_text(value: Any) -> str:
    if isinstance(value, list):
        value = " ".join(str(v) for v in value if v)
    return re.sub(r"\s+", " ", str(value or "")).strip()


def _parse_date(value: Any) -> datetime | None:
    if not value:
        return None
    if isinstance(value, str):
        try:
            return datetime.fromisoformat(value[:10])
        except ValueError:
            return None
    if isinstance(value, dict):
        parts = value.get("date-parts") or []
        if parts and parts[0]:
            year = int(parts[0][0])
            month = int(parts[0][1]) if len(parts[0]) > 1 else 1
            day = int(parts[0][2]) if len(parts[0]) > 2 else 1
            return datetime(year, month, day)
    return None


def _crossref_authors(items: list[dict] | None) -> list[str]:
    authors = []
    for author in items or []:
        given = author.get("given") or ""
        family = author.get("family") or ""
        name = _clean_text(f"{given} {family}")
        if name:
            authors.append(name)
    return authors


def _best_url_from_crossref(item: dict) -> str | None:
    links = item.get("link") or []
    for link in links:
        url = link.get("URL")
        content_type = (link.get("content-type") or "").lower()
        if url and "pdf" in content_type:
            return url
    return None


def _openalex_authors(work: dict) -> list[str]:
    authors = []
    for row in work.get("authorships") or []:
        author = row.get("author") or {}
        name = _clean_text(author.get("display_name"))
        if name:
            authors.append(name)
    return authors


def _openalex_pdf_url(work: dict) -> str | None:
    best = work.get("best_oa_location") or {}
    primary = work.get("primary_location") or {}
    for location in (best, primary):
        pdf_url = location.get("pdf_url")
        if pdf_url:
            return pdf_url
    return None


class ScholarlyClient:
    """Small client for Crossref and OpenAlex metadata lookup."""

    def __init__(
        self,
        timeout_seconds: float | None = None,
        user_agent: str | None = None,
        crossref_base_url: str | None = None,
        openalex_base_url: str | None = None,
    ):
        self.timeout_seconds = (
            float(os.getenv("SCHOLARLY_API_TIMEOUT_SECONDS", "10"))
            if timeout_seconds is None
            else timeout_seconds
        )
        mailto = os.getenv("SCHOLARLY_API_MAILTO", "")
        default_agent = "StructuraScholar/0.1"
        if mailto:
            default_agent = f"{default_agent} (mailto:{mailto})"
        self.user_agent = user_agent or os.getenv("SCHOLARLY_API_USER_AGENT", default_agent)
        self.crossref_base_url = crossref_base_url or os.getenv(
            "CROSSREF_API_BASE_URL",
            "https://api.crossref.org",
        )
        self.openalex_base_url = openalex_base_url or os.getenv(
            "OPENALEX_API_BASE_URL",
            "https://api.openalex.org",
        )

    def get_crossref_by_doi(self, doi: str | None) -> ArxivPaperMetadata | None:
        doi = (doi or "").strip()
        if not doi:
            return None
        url = f"{self.crossref_base_url.rstrip('/')}/works/{doi}"
        data = self._get_json(url)
        message = (data or {}).get("message") or {}
        return self._crossref_item_to_metadata(message) if message else None

    def search_openalex_by_title(self, title: str, max_results: int = 5) -> list[ArxivPaperMetadata]:
        title = (title or "").strip()
        if not title:
            return []
        params = {
            "search": title,
            "per-page": max(1, min(int(max_results or 5), 25)),
        }
        mailto = os.getenv("SCHOLARLY_API_MAILTO", "")
        if mailto:
            params["mailto"] = mailto
        url = f"{self.openalex_base_url.rstrip('/')}/works"
        data = self._get_json(url, params=params)
        results = (data or {}).get("results") or []
        return [self._openalex_work_to_metadata(work) for work in results if work]

    def search_openalex_citing(
        self,
        doi: str | None = None,
        title: str | None = None,
        openalex_id: str | None = None,
        max_results: int = 20,
    ) -> list[ArxivPaperMetadata]:
        """Find papers that cite the given work via OpenAlex."""
        work = self._resolve_openalex_work(doi=doi, title=title, openalex_id=openalex_id)
        if not work:
            return []

        per_page = max(1, min(int(max_results or 20), 50))
        mailto = os.getenv("SCHOLARLY_API_MAILTO", "")
        params: dict[str, Any] = {"per-page": per_page}
        if mailto:
            params["mailto"] = mailto

        cited_by_url = work.get("cited_by_api_url")
        if cited_by_url:
            data = self._get_json(cited_by_url, params=params)
        else:
            work_id = _clean_text(work.get("id"))
            short_id = work_id.rstrip("/").rsplit("/", 1)[-1] if work_id else ""
            if not short_id:
                return []
            params["filter"] = f"cites:{short_id}"
            data = self._get_json(f"{self.openalex_base_url.rstrip('/')}/works", params=params)

        results = (data or {}).get("results") or []
        papers = []
        for item in results:
            metadata = self._openalex_work_to_metadata(item)
            metadata.source = "openalex_citing"
            papers.append(metadata)
        return papers

    def _resolve_openalex_work(
        self,
        doi: str | None = None,
        title: str | None = None,
        openalex_id: str | None = None,
    ) -> dict | None:
        mailto = os.getenv("SCHOLARLY_API_MAILTO", "")
        params = {"mailto": mailto} if mailto else None
        if openalex_id:
            raw = openalex_id.strip()
            if raw.startswith("https://"):
                url = raw
            else:
                url = f"{self.openalex_base_url.rstrip('/')}/works/{raw}"
            data = self._get_json(url, params=params)
            if data:
                return data

        clean_doi = (doi or "").strip().removeprefix("https://doi.org/")
        if clean_doi:
            url = f"{self.openalex_base_url.rstrip('/')}/works/doi:{quote(clean_doi, safe='')}"
            data = self._get_json(url, params=params)
            if data:
                return data

        results = self.search_openalex_by_title(title or "", max_results=1)
        if not results:
            return None
        # Re-query the exact OpenAlex URL when title search only returned normalized metadata.
        candidate = results[0]
        if candidate.abs_url and "openalex.org/" in candidate.abs_url:
            return self._get_json(candidate.abs_url, params=params)
        return None

    def _get_json(self, url: str, params: dict | None = None) -> dict | None:
        headers = {"User-Agent": self.user_agent}
        try:
            with httpx.Client(timeout=self.timeout_seconds, follow_redirects=True) as client:
                response = client.get(url, params=params, headers=headers)
            if response.status_code == 429:
                logger.warning("Scholarly API rate limited url=%s params=%s", url, params)
                return None
            response.raise_for_status()
            return response.json()
        except Exception as exc:
            logger.warning("Scholarly API request failed url=%s params=%s error=%s", url, params, exc)
            return None

    def _crossref_item_to_metadata(self, item: dict) -> ArxivPaperMetadata:
        title = _clean_text((item.get("title") or [""])[0])
        doi = item.get("DOI")
        published_at = (
            _parse_date(item.get("published-print"))
            or _parse_date(item.get("published-online"))
            or _parse_date(item.get("created"))
        )
        container = _clean_text((item.get("container-title") or [""])[0])
        categories = [container] if container else []
        url = item.get("URL")
        return ArxivPaperMetadata(
            arxiv_id="",
            title=title,
            authors=_crossref_authors(item.get("author")),
            summary=_clean_text(item.get("abstract")) or None,
            published_at=published_at,
            updated_at=_parse_date(item.get("indexed")),
            categories=categories,
            abs_url=url,
            pdf_url=_best_url_from_crossref(item),
            doi=doi,
            license=((item.get("license") or [{}])[0] or {}).get("URL"),
            source="crossref",
        )

    def _openalex_work_to_metadata(self, work: dict) -> ArxivPaperMetadata:
        ids = work.get("ids") or {}
        doi = ids.get("doi") or work.get("doi")
        if isinstance(doi, str):
            doi = doi.removeprefix("https://doi.org/")
        primary_location = work.get("primary_location") or {}
        source = primary_location.get("source") or {}
        categories = [
            _clean_text(source.get("display_name")),
            *[
                _clean_text(topic.get("display_name"))
                for topic in (work.get("topics") or [])[:3]
            ],
        ]
        return ArxivPaperMetadata(
            arxiv_id="",
            title=_clean_text(work.get("display_name") or work.get("title")),
            authors=_openalex_authors(work),
            summary=None,
            published_at=_parse_date(work.get("publication_date")),
            updated_at=_parse_date(work.get("updated_date")),
            categories=[c for c in categories if c],
            abs_url=work.get("doi") or work.get("id"),
            pdf_url=_openalex_pdf_url(work),
            doi=doi,
            license=((work.get("best_oa_location") or {}).get("license")),
            source="openalex",
        )
