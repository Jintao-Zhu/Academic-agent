"""项目级领域知识库 API 测试"""
import os

from backend import models


def _cleanup_overlay(project_id):
    path = f"workspace/domain_kb/project_{project_id}.json"
    if os.path.exists(path):
        os.remove(path)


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


def test_domain_kb_can_add_edit_and_delete_custom_concept(client, project_id):
    _cleanup_overlay(project_id)
    payload = {
        "name": "可解释策略",
        "category": "custom",
        "summary": "用于解释机器人策略动作来源的项目自定义概念。",
        "aliases": ["interpretable policy"],
    }
    created = client.post(f"/api/projects/{project_id}/domain-kb/concepts", json=payload)
    assert created.status_code == 200
    overview = created.json()["overview"]
    concept = [item for item in overview["concepts"] if item["name"] == "可解释策略"][0]
    assert concept["aliases"] == ["interpretable policy"]

    updated = client.post(
        f"/api/projects/{project_id}/domain-kb/concepts",
        json={
            "id": concept["id"],
            "name": "可解释机器人策略",
            "category": "custom",
            "summary": "更新后的定义。",
        },
    )
    assert updated.status_code == 200
    assert any(item["name"] == "可解释机器人策略" for item in updated.json()["overview"]["concepts"])

    deleted = client.delete(f"/api/projects/{project_id}/domain-kb/concepts/{concept['id']}")
    assert deleted.status_code == 200
    assert all(item["id"] != concept["id"] for item in deleted.json()["overview"]["concepts"])
    _cleanup_overlay(project_id)


def test_domain_kb_suggests_concepts_from_kg(client, parsed_paper, project_id):
    from backend.database import get_db
    from backend.main import app

    override = app.dependency_overrides[get_db]
    gen = override()
    db = next(gen)
    try:
        entity = models.KGEntity(
            entity_type="Method",
            display_name="Contrastive Policy Learning",
            canonical_name="contrastive policy learning",
        )
        db.add(entity)
        db.commit()
        db.refresh(entity)
        statement = models.KGStatement(
            statement_type="relation",
            subject_entity_id=entity.id,
            predicate="proposes",
            paper_id=parsed_paper["id"],
            confidence="0.9",
            status="trusted",
        )
        db.add(statement)
        db.commit()
    finally:
        db.close()
        try:
            next(gen)
        except StopIteration:
            pass

    r = client.get(f"/api/projects/{project_id}/domain-kb/suggestions")
    assert r.status_code == 200
    data = r.json()
    assert data["total"] >= 1
    assert data["items"][0]["name"] == "Contrastive Policy Learning"
    assert data["items"][0]["suggested_category"] == "methods"
