"""Gap Analysis API 测试"""


def test_gap_analysis_basic(client, parsed_paper, project_id):
    paper_id = parsed_paper["id"]
    payload = {
        "paper_ids": [paper_id],
        "dimensions": ["problem", "method", "datasets", "metrics"],
    }
    r = client.post(f"/api/projects/{project_id}/gap-analysis", json=payload)
    assert r.status_code == 200
    data = r.json()
    assert "covered_directions" in data
    assert "missing_directions" in data
    assert "potential_gaps" in data
    assert "evidence" in data


def test_gap_analysis_with_topic(client, parsed_paper, project_id):
    payload = {
        "dimensions": ["problem"],
        "topic": "不存在的主题XYZ",
    }
    r = client.post(f"/api/projects/{project_id}/gap-analysis", json=payload)
    assert r.status_code == 200
    data = r.json()
    assert len(data["potential_gaps"]) >= 1


def test_gap_analysis_empty_project(client, project_id):
    payload = {"dimensions": ["problem", "method"]}
    r = client.post(f"/api/projects/{project_id}/gap-analysis", json=payload)
    assert r.status_code == 200
    assert r.json()["covered_directions"] == []
    assert r.json()["evidence"] == []


def test_gap_analysis_invalid_dimensions(client, project_id):
    payload = {"dimensions": ["invalid_dim"]}
    r = client.post(f"/api/projects/{project_id}/gap-analysis", json=payload)
    assert r.status_code == 400


def test_gap_analysis_nonexistent_project(client):
    payload = {"dimensions": ["problem"]}
    r = client.post("/api/projects/99999/gap-analysis", json=payload)
    assert r.status_code == 404


def test_gap_analysis_default_all(client, parsed_paper, project_id):
    """不传 paper_ids 和 dimensions，默认使用全部"""
    r = client.post(f"/api/projects/{project_id}/gap-analysis", json={})
    assert r.status_code == 200
    assert len(r.json()["covered_directions"]) >= 1
