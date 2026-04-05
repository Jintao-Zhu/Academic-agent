"""外部导入和参考文献相关测试"""
import pytest
from fastapi.testclient import TestClient


class TestPaperImport:
    """POST /api/papers/import"""

    def test_import_by_doi(self, client: TestClient, project_id):
        r = client.post("/api/papers/import", json={
            "project_id": project_id,
            "doi": "10.1234/test.2024",
        })
        assert r.status_code == 200
        data = r.json()
        assert data["paper_id"] > 0
        assert data["source_type"] == "doi"
        assert "title" in data
        assert "message" in data

    def test_import_by_arxiv(self, client: TestClient, project_id):
        r = client.post("/api/papers/import", json={
            "project_id": project_id,
            "arxiv_id": "2301.07041",
        })
        assert r.status_code == 200
        data = r.json()
        assert data["source_type"] == "arxiv"
        assert data["paper_id"] > 0

    def test_import_by_url(self, client: TestClient, project_id):
        r = client.post("/api/papers/import", json={
            "project_id": project_id,
            "url": "https://example.com/paper.pdf",
        })
        assert r.status_code == 200
        data = r.json()
        assert data["source_type"] == "url"

    def test_import_no_source(self, client: TestClient, project_id):
        """未提供任何来源"""
        r = client.post("/api/papers/import", json={
            "project_id": project_id,
        })
        assert r.status_code == 400

    def test_import_nonexistent_project(self, client: TestClient):
        r = client.post("/api/papers/import", json={
            "project_id": 9999,
            "doi": "10.1234/test",
        })
        assert r.status_code == 404

    def test_import_appears_in_project_papers(self, client: TestClient, project_id):
        """导入的论文应出现在项目论文列表中"""
        client.post("/api/papers/import", json={
            "project_id": project_id,
            "doi": "10.5678/list_test",
        })
        r = client.get(f"/api/projects/{project_id}/papers")
        papers = r.json()["items"]
        assert any("10.5678/list_test" in (p.get("doi") or "") for p in papers)


class TestReferences:
    """参考文献提取和查询"""

    def test_get_references_empty(self, client: TestClient, paper_with_nodes):
        """有节点但未提取参考文献"""
        paper_id = paper_with_nodes["id"]
        r = client.get(f"/api/papers/{paper_id}/references")
        assert r.status_code == 200
        data = r.json()
        assert data["total"] == 0
        assert data["items"] == []

    def test_extract_references(self, client: TestClient, paper_with_nodes):
        """触发参考文献提取"""
        paper_id = paper_with_nodes["id"]
        r = client.post(f"/api/papers/{paper_id}/references/extract")
        assert r.status_code == 200
        data = r.json()
        assert "items" in data
        assert "total" in data

    def test_extract_references_nonexistent(self, client: TestClient):
        r = client.post("/api/papers/9999/references/extract")
        assert r.status_code == 404

    def test_extract_references_unparsed(self, client: TestClient, uploaded_paper):
        """未解析的论文不能提取参考文献"""
        paper_id = uploaded_paper["id"]
        r = client.post(f"/api/papers/{paper_id}/references/extract")
        assert r.status_code == 400

    def test_references_nonexistent_paper(self, client: TestClient):
        r = client.get("/api/papers/9999/references")
        assert r.status_code == 404
