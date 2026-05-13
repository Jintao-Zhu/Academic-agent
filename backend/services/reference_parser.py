"""Reference parsing helpers for arXiv expansion import.

The MVP intentionally stays rule-based: it extracts a References section,
splits bibliography entries, and identifies arXiv IDs/DOIs with conservative
regular expressions. The public functions are small so GROBID/CERMINE can
replace the internals later without changing the service layer.
"""
from __future__ import annotations

from dataclasses import dataclass, field
import re
from typing import Optional


ARXIV_ID_PATTERN = re.compile(
    r"""
    (?:
        arxiv\s*[:.]\s*
        | arxiv\.org/(?:abs|pdf)/
        | 10\.48550/arxiv\.
    )?
    (
        (?:\d{4}\.\d{4,5}|[a-z-]+(?:\.[A-Z]{2})?/\d{7})
        (?:v\d+)?
    )
    (?:\.pdf)?
    """,
    re.IGNORECASE | re.VERBOSE,
)

DOI_PATTERN = re.compile(r"\b(10\.\d{4,9}/[-._;()/:A-Z0-9]+)", re.IGNORECASE)
YEAR_PATTERN = re.compile(r"\b(19|20)\d{2}\b")
NON_REFERENCE_TITLE_RE = re.compile(
    r"\b("
    r"in this paper|we |we,|we\.|our |our,|our\.|"
    r"experiments?|results?|table|figure|appendix|"
    r"ethics|reproducibility|limitations?|future work|"
    r"let |where |therefore|respectively"
    r")\b",
    re.IGNORECASE,
)


@dataclass
class ParsedReferenceData:
    raw_text: str
    title: Optional[str] = None
    authors: list[str] = field(default_factory=list)
    year: Optional[int] = None
    doi: Optional[str] = None
    arxiv_id: Optional[str] = None
    arxiv_ids: list[str] = field(default_factory=list)
    parse_status: str = "partial"


def normalize_arxiv_id(arxiv_id: str | None, strip_version: bool = False) -> str | None:
    if not arxiv_id:
        return None
    clean = arxiv_id.strip()
    clean = re.sub(r"(?i)^arxiv\s*[:.]\s*", "", clean)
    clean = re.sub(r"(?i)^https?://arxiv\.org/(?:abs|pdf)/", "", clean)
    clean = clean[:-4] if clean.lower().endswith(".pdf") else clean
    if strip_version:
        clean = re.sub(r"v\d+$", "", clean, flags=re.IGNORECASE)
    return clean


def extract_arxiv_ids(text: str) -> list[str]:
    """Extract unique arXiv identifiers from free text."""
    if not text:
        return []

    ids: list[str] = []
    seen: set[str] = set()
    for match in ARXIV_ID_PATTERN.finditer(text):
        value = normalize_arxiv_id(match.group(1))
        if not value:
            continue
        key = value.lower()
        if key not in seen:
            ids.append(value)
            seen.add(key)
    return ids


def extract_doi(text: str) -> Optional[str]:
    if not text:
        return None
    match = DOI_PATTERN.search(text)
    if not match:
        return None
    return match.group(1).rstrip(".,;)]}")


def extract_references_section(text: str) -> str:
    """Return the bibliography section from parsed paper text."""
    if not text:
        return ""

    heading_re = re.compile(
        r"(?im)^\s*(?:#{1,6}\s*)?(references|bibliography|参考文献)\s*$"
    )
    matches = list(heading_re.finditer(text))
    if not matches:
        return ""

    start = matches[-1].start()
    tail = text[start:]

    stop_re = re.compile(
        r"(?im)^\s*(?:#{1,6}\s*)?"
        r"(appendix|acknowledg(?:e)?ments?|supplementary material|"
        r"ethics(?: and reproducibility statement)?|reproducibility statement|"
        r"broader impact|limitations?|future work)"
        r"\s*$"
    )
    stop = stop_re.search(tail, pos=1)
    if stop:
        return tail[: stop.start()].strip()
    return tail.strip()


def _strip_reference_heading(ref_text: str) -> str:
    return re.sub(
        r"(?im)^\s*(?:#{1,6}\s*)?(references|bibliography|参考文献)\s*$",
        "",
        ref_text,
        count=1,
    ).strip()


def split_reference_entries(ref_text: str) -> list[str]:
    """Split a References section into individual entries."""
    body = _strip_reference_heading(ref_text or "")
    if not body:
        return []

    marker_re = re.compile(r"(?m)^\s*(?:\[(\d+)\]|(\d+)[.)])\s+")
    matches = list(marker_re.finditer(body))
    entries: list[str] = []
    if matches:
        for idx, match in enumerate(matches):
            start = match.end()
            end = matches[idx + 1].start() if idx + 1 < len(matches) else len(body)
            entry = body[start:end].strip()
            if len(entry) > 8:
                entries.append(entry)
        return entries

    # Fall back to paragraph splitting, then a lighter line-based heuristic.
    paragraphs = [p.strip() for p in re.split(r"\n\s*\n", body) if len(p.strip()) > 8]
    if len(paragraphs) > 1:
        return paragraphs

    return [line.strip() for line in body.splitlines() if len(line.strip()) > 12]


def _guess_title(raw: str) -> Optional[str]:
    quoted = re.search(r'["“”](.+?)["“”]', raw)
    if quoted:
        return quoted.group(1).strip()

    parts = [p.strip() for p in re.split(r"\.\s+", raw) if p.strip()]
    # Typical references are "Authors. Title. Venue, year."
    if len(parts) >= 2 and 8 <= len(parts[1]) <= 240:
        return parts[1].strip(" .")
    if parts and 8 <= len(parts[0]) <= 240 and not YEAR_PATTERN.search(parts[0]):
        return parts[0].strip(" .")
    return None


def _guess_authors(raw: str, title: Optional[str]) -> list[str]:
    if not raw or not title or title not in raw:
        return []
    prefix = raw.split(title, 1)[0].strip(" .")
    prefix = re.sub(r"^\s*(?:\[\d+\]|\d+[.)])\s*", "", prefix)
    if not prefix or len(prefix) > 240:
        return []
    pieces = re.split(r"\s+(?:and|&)\s+|,\s+", prefix)
    authors = [p.strip() for p in pieces if 2 <= len(p.strip()) <= 80]
    return authors[:20]


def is_title_searchable_reference(parsed: ParsedReferenceData) -> bool:
    """Return whether a parsed entry is safe enough for an arXiv title search."""
    title = re.sub(r"\s+", " ", (parsed.title or "")).strip()
    if not title:
        return False
    if "\n" in (parsed.title or ""):
        return False
    words = title.split()
    if not (3 <= len(words) <= 24):
        return False
    if len(title) > 180:
        return False
    if NON_REFERENCE_TITLE_RE.search(title):
        return False
    if not (parsed.authors or parsed.year or parsed.doi):
        return False
    return True


def parse_reference_entry(entry_text: str) -> ParsedReferenceData:
    raw = (entry_text or "").strip()
    arxiv_ids = extract_arxiv_ids(raw)
    doi = extract_doi(raw)

    year = None
    year_match = YEAR_PATTERN.search(raw)
    if year_match:
        try:
            year = int(year_match.group(0))
        except ValueError:
            year = None

    title = _guess_title(raw)
    authors = _guess_authors(raw, title)

    status = "parsed" if arxiv_ids or doi or title else "failed"
    return ParsedReferenceData(
        raw_text=raw,
        title=title,
        authors=authors,
        year=year,
        doi=doi,
        arxiv_id=arxiv_ids[0] if arxiv_ids else None,
        arxiv_ids=arxiv_ids,
        parse_status=status,
    )
