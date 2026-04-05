"""Matrix API 测试"""


def test_matrix_with_papers(client, parsed_paper, project_id):
    r = client.post(f"/api/projects/{project_id}/matrix/build")
    assert r.status_code == 200
    data = r.json()
    assert "papers" in data
    assert "dimensions" in data
    assert "rows" in data
    assert data["dimensions"] == ["problem", "method", "datasets", "metrics"]
    assert len(data["rows"]) >= 1


def test_matrix_get(client, parsed_paper, project_id):
    r = client.get(f"/api/projects/{project_id}/matrix")
    assert r.status_code == 200
    assert len(r.json()["rows"]) >= 1


def test_matrix_empty_project(client, project_id):
    r = client.get(f"/api/projects/{project_id}/matrix")
    assert r.status_code == 200
    assert r.json()["rows"] == []
    assert r.json()["papers"] == []


def test_matrix_nonexistent_project(client):
    r = client.get("/api/projects/99999/matrix")
    assert r.status_code == 404
