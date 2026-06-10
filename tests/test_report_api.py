"""Project report generation API tests."""


def test_generate_literature_review_report(client, parsed_paper, project_id):
    payload = {
        "report_type": "literature_review",
        "language": "zh",
        "topic": "强化学习控制",
        "include_gap": True,
        "include_kg": True,
        "include_references": True,
    }
    r = client.post(f"/api/projects/{project_id}/report/generate", json=payload)
    assert r.status_code == 200
    data = r.json()
    assert data["project_id"] == project_id
    assert data["format"] == "markdown"
    assert "强化学习控制" in data["title"]
    assert "# " in data["markdown"]
    assert "结构化对比" in data["markdown"]
    assert "参考文献" in data["markdown"]
    assert data["stats"]["paper_count"] >= 1
    assert len(data["outline"]) >= 4
    assert len(data["sources"]) >= 1


def test_generate_report_rejects_foreign_paper(client, parsed_paper, project_id):
    other_project = client.post("/api/projects/", json={"name": "other"}).json()
    payload = {
        "paper_ids": [parsed_paper["id"]],
        "language": "en",
    }
    r = client.post(f"/api/projects/{other_project['id']}/report/generate", json=payload)
    assert r.status_code == 404
