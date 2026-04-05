"""Extraction API 测试"""


def test_extraction_after_parse(client, parsed_paper):
    paper_id = parsed_paper["id"]
    r = client.get(f"/api/papers/{paper_id}/extraction")
    assert r.status_code == 200
    data = r.json()
    assert len(data) >= 1
    item = data[0]
    assert "problem" in item
    assert "text" in item["problem"]
    assert "page" in item["problem"]
    assert "node_id" in item["problem"]
    assert "quote" in item["problem"]


def test_extraction_before_parse(client, uploaded_paper):
    paper_id = uploaded_paper["id"]
    r = client.get(f"/api/papers/{paper_id}/extraction")
    assert r.status_code == 200
    assert r.json() == []


def test_extraction_nonexistent_paper(client):
    r = client.get("/api/papers/99999/extraction")
    assert r.status_code == 404


def test_task_query(client, uploaded_paper):
    paper_id = uploaded_paper["id"]
    r = client.post(f"/api/papers/{paper_id}/parse")
    task_id = r.json()["id"]
    r2 = client.get(f"/api/tasks/{task_id}")
    assert r2.status_code == 200
    assert r2.json()["status"] == "success"


def test_task_nonexistent(client):
    r = client.get("/api/tasks/99999")
    assert r.status_code == 404
