from backend.services.reference_parser import (
    extract_arxiv_ids,
    extract_doi,
    extract_references_section,
    is_title_searchable_reference,
    parse_reference_entry,
    split_reference_entries,
)


def test_extract_arxiv_id_from_preprint_text():
    ids = extract_arxiv_ids("arXiv preprint arXiv:2304.13705")
    assert ids == ["2304.13705"]


def test_extract_arxiv_id_from_abs_url():
    ids = extract_arxiv_ids("[https://arxiv.org/abs/2303.04137](https://arxiv.org/abs/2303.04137)")
    assert ids == ["2303.04137"]


def test_extract_references_section_and_split_entries():
    text = """
    Abstract
    This is the body.

    References
    [1] Alice A. "First Paper." arXiv:2304.13705, 2023.
    [2] Bob B. Second Paper. arXiv:2303.04137, 2022.
    """
    section = extract_references_section(text)
    entries = split_reference_entries(section)
    assert len(entries) == 2
    assert "2304.13705" in entries[0]
    assert "2303.04137" in entries[1]


def test_parse_reference_entry_extracts_core_fields():
    parsed = parse_reference_entry('Alice A. "A Useful Paper." arXiv:2304.13705. doi:10.1234/example.2024')
    assert parsed.title == "A Useful Paper."
    assert parsed.arxiv_id == "2304.13705"
    assert parsed.doi == "10.1234/example.2024"


def test_extract_doi_strips_trailing_punctuation():
    assert extract_doi("See doi 10.1145/1234567.890123.") == "10.1145/1234567.890123"


def test_references_section_stops_before_ethics_statement():
    text = """
    References
    [1] Alice A. Real Paper Title. arXiv:2304.13705, 2023.

    Ethics and Reproducibility Statement
    In this paper, we employed Large Language Models solely for polishing the writing.
    """
    section = extract_references_section(text)
    assert "Real Paper Title" in section
    assert "Large Language Models solely for polishing" not in section


def test_title_search_guard_rejects_body_sentences():
    parsed = parse_reference_entry(
        "Ethics and Reproducibility Statement In this paper, we employed Large Language Models solely for polishing the writing"
    )
    assert is_title_searchable_reference(parsed) is False


def test_title_search_guard_accepts_normal_reference_title():
    parsed = parse_reference_entry("Alice Example. Example arXiv Papers. Proceedings of Tests, 2023.")
    assert parsed.title == "Example arXiv Papers"
    assert is_title_searchable_reference(parsed) is True
