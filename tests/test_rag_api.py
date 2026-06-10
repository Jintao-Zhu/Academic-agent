"""RAG 相关测试：索引构建 + 检索问答"""
import pytest
from fastapi.testclient import TestClient


class TestIndexPaper:
    """POST /api/papers/{paper_id}/index"""

    def test_index_after_parse(self, client: TestClient, paper_with_nodes):
        paper_id = paper_with_nodes["id"]
        r = client.post(f"/api/papers/{paper_id}/index")
        assert r.status_code == 200
        data = r.json()
        assert data["paper_id"] == paper_id
        assert data["chunks_created"] >= 1
        assert "message" in data

    def test_index_nonexistent_paper(self, client: TestClient):
        r = client.post("/api/papers/9999/index")
        assert r.status_code == 404

    def test_index_unparse_paper(self, client: TestClient, uploaded_paper):
        """未解析的论文不能建索引"""
        paper_id = uploaded_paper["id"]
        r = client.post(f"/api/papers/{paper_id}/index")
        assert r.status_code == 400

    def test_index_twice_replaces(self, client: TestClient, paper_with_nodes):
        """重复建索引应替换旧数据"""
        paper_id = paper_with_nodes["id"]
        r1 = client.post(f"/api/papers/{paper_id}/index")
        chunks1 = r1.json()["chunks_created"]
        r2 = client.post(f"/api/papers/{paper_id}/index")
        chunks2 = r2.json()["chunks_created"]
        assert chunks2 == chunks1  # 相同内容应产生相同数量


class TestRAGQuery:
    """POST /api/projects/{project_id}/rag/query"""

    def test_query_with_index(self, client: TestClient, paper_with_nodes, project_id):
        paper_id = paper_with_nodes["id"]
        # 先建索引
        client.post(f"/api/papers/{paper_id}/index")
        # 再查询
        r = client.post(
            f"/api/projects/{project_id}/rag/query",
            json={"question": "这篇论文讲了什么？"}
        )
        assert r.status_code == 200
        data = r.json()
        assert "answer" in data
        assert "sources" in data
        assert isinstance(data["sources"], list)
        assert len(data["sources"]) > 0

    def test_query_sources_have_provenance(self, client: TestClient, paper_with_nodes, project_id):
        paper_id = paper_with_nodes["id"]
        client.post(f"/api/papers/{paper_id}/index")
        r = client.post(
            f"/api/projects/{project_id}/rag/query",
            json={"question": "reinforcement learning", "top_k": 3}
        )
        data = r.json()
        assert len(data["sources"]) > 0
        src = data["sources"][0]
        assert "paper_id" in src
        assert "paper_title" in src
        assert "node_id" in src
        assert "page" in src
        assert "content" in src
        assert "score" in src

    def test_query_no_index(self, client: TestClient, project_id):
        """项目有论文但没有索引"""
        r = client.post(
            f"/api/projects/{project_id}/rag/query",
            json={"question": "test"}
        )
        assert r.status_code == 200
        data = r.json()
        assert "answer" in data

    def test_query_nonexistent_project(self, client: TestClient):
        r = client.post(
            "/api/projects/9999/rag/query",
            json={"question": "test"}
        )
        assert r.status_code == 404

    def test_query_custom_top_k(self, client: TestClient, paper_with_nodes, project_id):
        paper_id = paper_with_nodes["id"]
        client.post(f"/api/papers/{paper_id}/index")
        r = client.post(
            f"/api/projects/{project_id}/rag/query",
            json={"question": "test", "top_k": 1}
        )
        assert r.status_code == 200
        data = r.json()
        assert len(data["sources"]) <= 1

    def test_query_source_type_filter(self, client: TestClient, paper_with_nodes, project_id):
        paper_id = paper_with_nodes["id"]
        client.post(f"/api/papers/{paper_id}/index")
        r = client.post(
            f"/api/projects/{project_id}/rag/query",
            json={
                "question": "reinforcement learning",
                "top_k": 5,
                "source_types": ["text"],
            }
        )
        assert r.status_code == 200
        data = r.json()
        assert all(src["source_type"] == "text" for src in data["sources"])
        assert data["retrieval_stats"]["retrieval_mode"] == "hybrid"

    def test_query_rejects_papers_outside_project_filter(self, client: TestClient, project_id):
        r = client.post(
            f"/api/projects/{project_id}/rag/query",
            json={
                "question": "test",
                "paper_ids": [999999],
            }
        )
        assert r.status_code == 200
        data = r.json()
        assert data["sources"] == []
        assert data["retrieval_stats"]["effective_papers"] == 0
