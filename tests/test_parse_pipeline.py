"""Parse Pipeline 测试"""

from backend.services.asset_extractor import AssetExtractor
from backend.services.extraction_service import ExtractionService
from backend.services.pdf_parser import PDFParser


def test_parse_paper(client, uploaded_paper):
    paper_id = uploaded_paper["id"]
    r = client.post(f"/api/papers/{paper_id}/parse")
    assert r.status_code == 200
    data = r.json()
    assert data["status"] == "success"
    assert data["task_type"] == "parse"


def test_parse_nonexistent_paper(client):
    r = client.post("/api/papers/99999/parse")
    assert r.status_code == 404


def test_paper_status_after_parse(client, uploaded_paper):
    paper_id = uploaded_paper["id"]
    client.post(f"/api/papers/{paper_id}/parse")
    r = client.get(f"/api/papers/{paper_id}")
    assert r.json()["status"] == "ready"


def test_nodes_created_after_parse(client, parsed_paper):
    paper_id = parsed_paper["id"]
    r = client.get(f"/api/papers/{paper_id}/nodes")
    assert r.status_code == 200
    # 即使空 PDF 也不应报错，nodes 可以为空列表
    assert isinstance(r.json(), list)


def test_assets_after_parse(client, parsed_paper):
    paper_id = parsed_paper["id"]
    r = client.get(f"/api/papers/{paper_id}/assets")
    assert r.status_code == 200
    assert isinstance(r.json(), list)


def test_parse_generates_fallback_markdown_when_marker_missing(client, uploaded_paper, monkeypatch):
    monkeypatch.setattr(PDFParser, 'parse_with_marker', staticmethod(lambda *_args, **_kwargs: None))
    monkeypatch.setattr(
        PDFParser,
        'extract_text',
        staticmethod(lambda *_args, **_kwargs: {
            'text': 'Abstract\n\nThis is a fallback parse body for testing.',
            'page_count': 1,
            'is_native': True,
            'quality_low': False,
            'pages': [
                {
                    'page': 1,
                    'text': 'Abstract\n\nThis is a fallback parse body for testing.',
                }
            ],
        }),
    )
    monkeypatch.setattr(AssetExtractor, 'extract_assets_from_pdf', staticmethod(lambda *_args, **_kwargs: []))
    monkeypatch.setattr(
        ExtractionService,
        'extract',
        lambda self, *_args, **_kwargs: {
            'problem': {'summary': 'p', 'evidence': []},
            'method': {'summary': 'm', 'evidence': []},
            'datasets': {'summary': 'd', 'evidence': []},
            'metrics': {'summary': 'mt', 'evidence': []},
            'version': 'test-fallback',
        },
    )

    paper_id = uploaded_paper['id']
    r = client.post(f"/api/papers/{paper_id}/parse")
    assert r.status_code == 200

    paper_resp = client.get(f"/api/papers/{paper_id}")
    assert paper_resp.status_code == 200
    assert 'fallback parse body for testing' in (paper_resp.json().get('markdown_content') or '')
