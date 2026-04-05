"""Project API 测试"""


def test_create_project(client):
    r = client.post("/api/projects/", json={"name": "My Project"})
    assert r.status_code == 200
    assert r.json()["name"] == "My Project"
    assert "id" in r.json()


def test_list_projects(client, project_id):
    r = client.get("/api/projects/")
    assert r.status_code == 200
    data = r.json()
    assert "items" in data
    assert "total" in data
    assert data["total"] >= 1
    assert len(data["items"]) >= 1


def test_get_project(client, project_id):
    r = client.get(f"/api/projects/{project_id}")
    assert r.status_code == 200
    assert r.json()["id"] == project_id


def test_get_project_not_found(client):
    r = client.get("/api/projects/99999")
    assert r.status_code == 404


def test_get_project_papers(client, project_id):
    r = client.get(f"/api/projects/{project_id}/papers")
    assert r.status_code == 200
    data = r.json()
    assert "items" in data
    assert "total" in data
    assert data["total"] == 0


def test_get_project_papers_with_status_filter(client, parsed_paper, project_id):
    r = client.get(f"/api/projects/{project_id}/papers?status=ready")
    assert r.status_code == 200
    assert r.json()["total"] >= 1

    r2 = client.get(f"/api/projects/{project_id}/papers?status=failed")
    assert r2.json()["total"] == 0
