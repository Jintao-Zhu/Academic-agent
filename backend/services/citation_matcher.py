"""Match parsed references to arXiv metadata candidates."""
from __future__ import annotations

from dataclasses import dataclass
from difflib import SequenceMatcher
import re
from typing import Iterable, Optional

from backend.services.arxiv_client import ArxivPaperMetadata
from backend.services.reference_parser import ParsedReferenceData, normalize_arxiv_id


@dataclass
class ReferenceCandidateMatch:
    metadata: Optional[ArxivPaperMetadata]
    confidence: float
    status: str
    is_selected_default: bool
    reason: str


def normalize_title(title: str | None) -> str:
    value = (title or "").lower()
    value = re.sub(r"[^a-z0-9\s]", " ", value)
    value = re.sub(r"\s+", " ", value)
    return value.strip()


def title_similarity(a: str | None, b: str | None) -> float:
    left = normalize_title(a)
    right = normalize_title(b)
    if not left or not right:
        return 0.0
    if left == right:
        return 1.0
    return SequenceMatcher(None, left, right).ratio()


def _author_key(author: str) -> str:
    parts = re.sub(r"[^a-zA-Z\s-]", " ", author or "").lower().split()
    if not parts:
        return ""
    return parts[-1]


def author_overlap(ref_authors: Iterable[str] | None, arxiv_authors: Iterable[str] | None) -> float:
    ref_keys = {_author_key(a) for a in (ref_authors or []) if _author_key(a)}
    arxiv_keys = {_author_key(a) for a in (arxiv_authors or []) if _author_key(a)}
    if not ref_keys or not arxiv_keys:
        return 0.0
    return len(ref_keys & arxiv_keys) / max(1, min(len(ref_keys), len(arxiv_keys)))


def _same_arxiv_id(ref_id: str | None, candidate_id: str | None) -> bool:
    left = normalize_arxiv_id(ref_id, strip_version=True)
    right = normalize_arxiv_id(candidate_id, strip_version=True)
    return bool(left and right and left.lower() == right.lower())


def _score_candidate(ref: ParsedReferenceData, candidate: ArxivPaperMetadata) -> tuple[float, str]:
    if _same_arxiv_id(ref.arxiv_id, candidate.arxiv_id):
        return 0.99, "arxiv_id_exact"

    title_score = title_similarity(ref.title, candidate.title)
    overlap = author_overlap(ref.authors, candidate.authors)
    if title_score >= 0.99:
        return 0.96, "title_exact"
    if title_score >= 0.88 and overlap > 0:
        return min(0.95, 0.85 + title_score * 0.07 + overlap * 0.05), "title_author_overlap"
    if title_score >= 0.88:
        return min(0.85, 0.70 + title_score * 0.12), "title_only"
    if title_score >= 0.62 and overlap > 0:
        return min(0.84, 0.70 + title_score * 0.10 + overlap * 0.04), "title_author_partial"
    if title_score >= 0.62:
        return min(0.69, title_score), "keyword_title_similarity"
    return max(0.0, title_score * 0.6), "weak_match"


def _status_for(confidence: float) -> str:
    if confidence >= 0.95:
        return "high_confidence"
    if confidence >= 0.70:
        return "low_confidence"
    return "unmatched"


def match_reference_to_arxiv(
    ref: ParsedReferenceData,
    candidates: list[ArxivPaperMetadata],
) -> ReferenceCandidateMatch:
    if not candidates:
        return ReferenceCandidateMatch(None, 0.0, "unmatched", False, "no_candidates")

    scored = sorted(
        ((_score_candidate(ref, candidate), candidate) for candidate in candidates),
        key=lambda item: item[0][0],
        reverse=True,
    )
    (best_score, reason), best = scored[0]
    status = _status_for(best_score)

    if len(scored) > 1:
        second_score = scored[1][0][0]
        if best_score < 0.98 and abs(best_score - second_score) <= 0.03:
            status = "ambiguous"

    return ReferenceCandidateMatch(
        metadata=best,
        confidence=round(best_score, 4),
        status=status,
        is_selected_default=status == "high_confidence",
        reason=reason,
    )
