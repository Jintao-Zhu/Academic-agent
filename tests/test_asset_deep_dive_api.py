import json


def _db_session_from_app():
    from backend.database import get_db
    from backend.main import app

    override = app.dependency_overrides[get_db]
    gen = override()
    db = next(gen)
    return db, gen


def _seed_table_asset(project_id: int):
    from backend import models

    db, gen = _db_session_from_app()
    try:
        paper = models.Paper(
            project_id=project_id,
            title="Result Table Paper",
            pdf_path="workspace/uploads/test.pdf",
            status="ready",
            source_type="upload",
        )
        db.add(paper)
        db.flush()

        table = {
            "headers": ["Method", "Dataset", "Accuracy"],
            "rows": [["Baseline", "CIFAR-10", "88.1%"], ["Ours", "CIFAR-10", "92.4%"]],
            "markdown": "| Method | Dataset | Accuracy |",
        }
        asset = models.Asset(
            paper_id=paper.id,
            asset_type="table",
            page=3,
            caption="Table 1: Accuracy on CIFAR-10.",
            structured_content_json=json.dumps(table),
            parse_status="success",
        )
        db.add(asset)
        db.commit()
        return paper.id, asset.id
    finally:
        db.close()
        try:
            next(gen)
        except StopIteration:
            pass


def test_export_table_csv(client, project_id):
    paper_id, asset_id = _seed_table_asset(project_id)

    response = client.get(f"/api/papers/{paper_id}/assets/{asset_id}/table/export?format=csv")

    assert response.status_code == 200
    assert "Method,Dataset,Accuracy" in response.text
    assert "Ours,CIFAR-10,92.4%" in response.text


def test_deep_analyze_extracts_result_facts(client, project_id):
    paper_id, asset_id = _seed_table_asset(project_id)

    response = client.post(f"/api/papers/{paper_id}/assets/{asset_id}/deep-analyze")

    assert response.status_code == 200
    data = response.json()
    assert data["table"]["row_count"] == 2
    assert data["result_facts"]
    assert data["result_facts"][0]["metric"] == "Accuracy"
    assert data["result_facts"][0]["value"] == "88.1%"


def test_build_asset_kg_facts(client, project_id):
    paper_id, asset_id = _seed_table_asset(project_id)

    response = client.post(f"/api/papers/{paper_id}/assets/{asset_id}/kg-facts")

    assert response.status_code == 200
    data = response.json()
    assert data["created_statements"] >= 2
    assert len(data["statement_ids"]) >= 2

    from backend import models
    db, gen = _db_session_from_app()
    try:
        evidence_count = db.query(models.KGEvidenceLink).filter(
            models.KGEvidenceLink.asset_id == asset_id
        ).count()
        assert evidence_count >= 2
    finally:
        db.close()
        try:
            next(gen)
        except StopIteration:
            pass
