"""项目级领域知识库 API 测试"""


def test_domain_kb_overview_is_project_scoped(client, project_id):
    r = client.get(f"/api/projects/{project_id}/domain-kb/overview")
    assert r.status_code == 200
    data = r.json()
    assert data["title"].startswith("test_project")
    assert data["stats"]["categories"] >= 1


def test_domain_kb_search_is_project_scoped(client, project_id):
    r = client.get(
        f"/api/projects/{project_id}/domain-kb/search",
        params={"q": "核心概念", "limit": 3},
    )
    assert r.status_code == 200
    data = r.json()
    assert data["query"] == "核心概念"
    assert "answer" in data
    assert "matched_concepts" in data


def test_domain_kb_project_not_found(client):
    r = client.get("/api/projects/99999/domain-kb/overview")
    assert r.status_code == 404


def test_domain_kb_non_robot_project_uses_generic_template(client):
    created = client.post("/api/projects/", json={"name": "NLP Survey", "scenario": "review"})
    assert created.status_code == 200
    pid = created.json()["id"]

    r = client.get(f"/api/projects/{pid}/domain-kb/overview")
    assert r.status_code == 200
    data = r.json()

    assert data["domain_id"] == "project_research_domain"
    assert data["title"].startswith("NLP Survey")
    assert "综述导向" in data["subtitle"]
