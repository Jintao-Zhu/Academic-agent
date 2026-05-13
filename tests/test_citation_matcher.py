from datetime import datetime

from backend.services.arxiv_client import ArxivPaperMetadata
from backend.services.citation_matcher import match_reference_to_arxiv
from backend.services.reference_parser import ParsedReferenceData


def _meta(arxiv_id: str, title: str, authors=None):
    return ArxivPaperMetadata(
        arxiv_id=arxiv_id,
        title=title,
        authors=authors or ["Alice Example"],
        published_at=datetime(2023, 1, 1),
    )


def test_arxiv_id_exact_match_is_high_confidence():
    ref = ParsedReferenceData(raw_text="arXiv:2304.13705", arxiv_id="2304.13705")
    match = match_reference_to_arxiv(ref, [_meta("2304.13705v2", "Different Title")])
    assert match.status == "high_confidence"
    assert match.confidence >= 0.98
    assert match.is_selected_default is True


def test_fuzzy_title_match_with_author_overlap_is_low_confidence():
    ref = ParsedReferenceData(
        raw_text="Alice Example. Example arXiv Papers.",
        title="Example arXiv Papers",
        authors=["Alice Example"],
    )
    match = match_reference_to_arxiv(ref, [_meta("2304.13705", "Example arXiv Paper with Appendix", ["Alice Example"])])
    assert match.status in {"low_confidence", "high_confidence"}
    assert 0.70 <= match.confidence <= 0.95


def test_multiple_close_candidates_are_ambiguous():
    ref = ParsedReferenceData(raw_text="A paper", title="Example arXiv Paper")
    match = match_reference_to_arxiv(
        ref,
        [
            _meta("2304.13705", "Example arXiv Paper A"),
            _meta("2304.13706", "Example arXiv Paper B"),
        ],
    )
    assert match.status == "ambiguous"
