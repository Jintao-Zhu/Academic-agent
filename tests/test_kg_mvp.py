import json

from backend.main import app
from backend.database import get_db
from backend import models
from backend.services.entity_normalizer import EntityNormalizer
from backend.services.statement_validator import StatementValidator


def _get_db_session():
    override = app.dependency_overrides.get(get_db)
    if override:
        gen = override()
        return next(gen)
    raise RuntimeError("test db override not found")


def _seed_paper_with_extraction(client, project_id, dummy_pdf):
    with open(dummy_pdf, "rb") as f:
        r = client.post(
            "/api/papers/upload",
            data={"project_id": project_id},
            files={"file": ("seed.pdf", f, "application/pdf")},
        )
    paper = r.json()
    paper_id = paper["id"]

    db = _get_db_session()
    p = db.query(models.Paper).filter(models.Paper.id == paper_id).first()
    p.status = "ready"
    db.add(p)

    n1 = models.DocumentNode(
        paper_id=paper_id,
        level=1,
        order_index=0,
        title="Method",
        content="We propose FooNet and evaluate on ILSVRC2012 with Top-1 Acc 85.2%.",
    )
    db.add(n1)
    db.flush()

    ext = models.PaperExtraction(
        paper_id=paper_id,
        problem_text="Image classification under standard setting",
        problem_page=1,
        problem_node_id=n1.id,
        problem_quote="Image classification task.",
        method_text="FooNet",
        method_page=1,
        method_node_id=n1.id,
        method_quote="We propose FooNet.",
        datasets_text="ILSVRC2012",
        datasets_page=1,
        datasets_node_id=n1.id,
        datasets_quote="Evaluated on ILSVRC2012.",
        metrics_text="Top-1 Acc 85.2%",
        metrics_page=1,
        metrics_node_id=n1.id,
        metrics_quote="Top-1 Acc 85.2%.",
        raw_llm_output="No obvious limitation",
        confidence="0.9",
        version="v4-mock",
    )
    db.add(ext)
    db.flush()

    db.add(models.ExtractionEvidence(
        paper_extraction_id=ext.id,
        dimension="method",
        evidence_type="text",
        page=1,
        node_id=n1.id,
        quote="We propose FooNet.",
    ))
    db.add(models.ExtractionEvidence(
        paper_extraction_id=ext.id,
        dimension="datasets",
        evidence_type="text",
        page=1,
        node_id=n1.id,
        quote="Evaluated on ILSVRC2012.",
    ))
    db.add(models.ExtractionEvidence(
        paper_extraction_id=ext.id,
        dimension="metrics",
        evidence_type="text",
        page=1,
        node_id=n1.id,
        quote="Top-1 Acc 85.2%.",
    ))
    db.commit()

    return paper_id


def test_entity_normalization_dataset_metric(client):
    db = _get_db_session()
    normalizer = EntityNormalizer(db)
    normalizer.ensure_builtin_dictionary()

    ds = normalizer.normalize_entity("Dataset", "ILSVRC2012")
    mt = normalizer.normalize_entity("Metric", "Accuracy@1")

    assert ds["canonical_name"] == "ImageNet-1K"
    assert mt["canonical_name"] == "Top-1 Accuracy"


def test_result_validation_missing_dataset_metric_not_trusted(client):
    db = _get_db_session()

    paper = models.Paper(project_id=1, title="p", pdf_path="x", status="ready")
    db.add(paper)
    db.flush()

    statement = models.KGStatement(
        statement_type="result",
        subject_entity_id=None,
        predicate="reports_result",
        object_entity_id=None,
        value_text="85.2%",
        qualifiers_json=json.dumps({"dataset_entity_id": None, "metric_entity_id": None}),
        paper_id=paper.id,
        confidence="0.7",
        status="candidate",
    )
    db.add(statement)
    db.flush()

    db.add(models.KGEvidenceLink(
        statement_id=statement.id,
        paper_id=paper.id,
        page=1,
        snippet="Top-1 Acc 85.2%",
        support_type="text",
    ))
    db.commit()

    validator = StatementValidator(db)
    result = validator.validate_statement(statement)
    db.commit()

    assert result["status"] != "trusted"


def test_trusted_statement_has_evidence(client, project_id, dummy_pdf):
    paper_id = _seed_paper_with_extraction(client, project_id, dummy_pdf)

    r = client.post(f"/api/kg/papers/{paper_id}/build")
    assert r.status_code == 200
    assert r.json()["trusted"] >= 1

    facts = client.get(f"/api/kg/papers/{paper_id}/facts")
    assert facts.status_code == 200
    data = facts.json()

    trusted_ids = [s["id"] for s in data["statements"] if s["status"] == "trusted"]
    evidence_statement_ids = {e["statement_id"] for e in data["evidences"]}

    assert trusted_ids
    assert all(sid in evidence_statement_ids for sid in trusted_ids if sid)


def test_hybrid_retrieval_graph_first(client, project_id, dummy_pdf):
    paper_id = _seed_paper_with_extraction(client, project_id, dummy_pdf)

    rb = client.post(f"/api/kg/papers/{paper_id}/build")
    assert rb.status_code == 200

    idx = client.post(f"/api/papers/{paper_id}/index")
    assert idx.status_code == 200

    q = client.post(
        f"/api/projects/{project_id}/rag/query",
        json={"question": "FooNet 在 ILSVRC2012 上的 Top-1 Acc 是多少？", "top_k": 3},
    )
    assert q.status_code == 200
    body = q.json()
    assert body.get("graph_statements") is not None
    assert len(body.get("graph_statements") or []) >= 1
    assert body.get("evidence_pack") is not None


def test_project_graph_aggregates_entities_edges_and_results(client, project_id, dummy_pdf):
    paper_id = _seed_paper_with_extraction(client, project_id, dummy_pdf)

    rb = client.post(f"/api/kg/papers/{paper_id}/build")
    assert rb.status_code == 200

    graph = client.get(f"/api/kg/projects/{project_id}/graph?status=trusted")
    assert graph.status_code == 200
    data = graph.json()

    assert data["project_id"] == project_id
    assert "nodes" in data
    assert "edges" in data
    assert "results" in data
    assert data["stats"]["papers"] >= 1
    assert data["stats"]["edges"] == len(data["edges"])
    assert any(node["entity_type"] in {"Method", "Dataset", "Metric", "Evaluation"} for node in data["nodes"])
    assert len(data["results"]) >= 1


def test_rag_fallback_when_evidence_insufficient(client, project_id, dummy_pdf):
    # 有论文但无图谱/索引证据
    with open(dummy_pdf, "rb") as f:
        up = client.post(
            "/api/papers/upload",
            data={"project_id": project_id},
            files={"file": ("no_evidence.pdf", f, "application/pdf")},
        )
    assert up.status_code == 200

    q = client.post(
        f"/api/projects/{project_id}/rag/query",
        json={"question": "这个方法在该数据集上的结果是多少？"},
    )
    assert q.status_code == 200
    assert "证据不足" in q.json().get("answer", "")
