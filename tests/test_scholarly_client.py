from backend.services.scholarly_client import ScholarlyClient


def test_crossref_doi_metadata_mapping(monkeypatch):
    payload = {
        "message": {
            "title": ["Crossref Example Paper"],
            "author": [{"given": "Dana", "family": "DOI"}],
            "DOI": "10.1234/example.2024",
            "URL": "https://doi.org/10.1234/example.2024",
            "published-online": {"date-parts": [[2024, 1, 2]]},
            "container-title": ["Journal of Tests"],
        }
    }

    monkeypatch.setattr(ScholarlyClient, "_get_json", lambda self, url, params=None: payload)
    paper = ScholarlyClient().get_crossref_by_doi("10.1234/example.2024")

    assert paper.title == "Crossref Example Paper"
    assert paper.authors == ["Dana DOI"]
    assert paper.doi == "10.1234/example.2024"
    assert paper.source == "crossref"
    assert paper.year == 2024


def test_openalex_title_search_metadata_mapping(monkeypatch):
    payload = {
        "results": [
            {
                "display_name": "OpenAlex Example Paper",
                "doi": "https://doi.org/10.5555/openalex",
                "publication_date": "2023-05-06",
                "id": "https://openalex.org/W123",
                "authorships": [{"author": {"display_name": "Olivia Open"}}],
                "primary_location": {"source": {"display_name": "Test Conference"}},
                "best_oa_location": {
                    "pdf_url": "https://example.org/open.pdf",
                    "license": "cc-by",
                },
            }
        ]
    }

    captured = {}

    def fake_get_json(self, url, params=None):
        captured.update(params or {})
        return payload

    monkeypatch.setattr(ScholarlyClient, "_get_json", fake_get_json)
    papers = ScholarlyClient().search_openalex_by_title("OpenAlex Example Paper", max_results=3)

    assert captured["search"] == "OpenAlex Example Paper"
    assert captured["per-page"] == 3
    assert papers[0].title == "OpenAlex Example Paper"
    assert papers[0].authors == ["Olivia Open"]
    assert papers[0].doi == "10.5555/openalex"
    assert papers[0].pdf_url == "https://example.org/open.pdf"
    assert papers[0].source == "openalex"
