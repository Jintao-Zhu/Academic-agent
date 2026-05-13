from backend.services.arxiv_client import ArxivClient, parse_arxiv_atom


MOCK_ARXIV_XML = """<?xml version="1.0" encoding="UTF-8"?>
<feed xmlns="http://www.w3.org/2005/Atom" xmlns:arxiv="http://arxiv.org/schemas/atom">
  <entry>
    <id>http://arxiv.org/abs/2304.13705v2</id>
    <updated>2023-04-27T12:00:00Z</updated>
    <published>2023-04-26T12:00:00Z</published>
    <title>Example arXiv Paper</title>
    <summary>Short abstract.</summary>
    <author><name>Alice Example</name></author>
    <author><name>Bob Example</name></author>
    <arxiv:doi>10.48550/arXiv.2304.13705</arxiv:doi>
    <arxiv:primary_category term="cs.CL" />
    <category term="cs.CL" />
    <category term="cs.AI" />
    <link href="http://arxiv.org/abs/2304.13705v2" rel="alternate" type="text/html" />
    <link title="pdf" href="http://arxiv.org/pdf/2304.13705v2" rel="related" type="application/pdf" />
    <link href="http://creativecommons.org/licenses/by/4.0/" rel="license" />
  </entry>
</feed>
"""


def test_parse_arxiv_atom_metadata():
    papers = parse_arxiv_atom(MOCK_ARXIV_XML)
    assert len(papers) == 1
    paper = papers[0]
    assert paper.arxiv_id == "2304.13705v2"
    assert paper.title == "Example arXiv Paper"
    assert paper.authors == ["Alice Example", "Bob Example"]
    assert paper.year == 2023
    assert paper.categories == ["cs.CL", "cs.AI"]
    assert paper.pdf_url == "http://arxiv.org/pdf/2304.13705v2.pdf"
    assert paper.license == "http://creativecommons.org/licenses/by/4.0/"


def test_arxiv_client_get_by_id_is_mockable(monkeypatch):
    captured = {}

    def fake_request(self, params):
        captured.update(params)
        return MOCK_ARXIV_XML

    monkeypatch.setattr(ArxivClient, "_request", fake_request)
    client = ArxivClient(min_interval_seconds=0)
    paper = client.get_by_id("2304.13705")
    assert paper is not None
    assert captured["id_list"] == "2304.13705"
    assert paper.title == "Example arXiv Paper"


def test_arxiv_client_search_by_title_builds_title_query(monkeypatch):
    captured = {}

    def fake_request(self, params):
        captured.update(params)
        return MOCK_ARXIV_XML

    monkeypatch.setattr(ArxivClient, "_request", fake_request)
    ArxivClient(min_interval_seconds=0).search_by_title("Example arXiv Paper", max_results=3)
    assert captured["search_query"] == 'ti:"Example arXiv Paper"'
    assert captured["max_results"] == 3
