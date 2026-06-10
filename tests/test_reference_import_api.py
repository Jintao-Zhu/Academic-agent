from datetime import datetime

from backend import models, schemas
from backend.api.reference_import_router import (
    discover_reference_candidates,
    import_reference_candidates,
    list_reference_edges,
)
from backend.services.arxiv_client import ArxivClient, ArxivPaperMetadata
from backend.services.scholarly_client import ScholarlyClient
from backend.services.reference_import_service import ReferenceImportService


def _db_session_from_app():
    from backend.database import get_db
    from backend.main import app

    override = app.dependency_overrides.get(get_db)
    gen = override()
    db = next(gen)
    return db, gen


def _create_source_paper_with_arxiv_refs():
    db, gen = _db_session_from_app()
    try:
        project = models.Project(name="reference-expansion-test")
        db.add(project)
        db.commit()
        db.refresh(project)

        paper = models.Paper(
            project_id=project.id,
            title="Source Paper",
            pdf_path="",
            status="ready",
            source_type="upload",
            markdown_content="""
            # Source Paper
            Main text.

            References
            [1] Alice Example. Example arXiv Paper. arXiv:2304.13705, 2023.
            [2] Bob Example. Another arXiv Paper. https://arxiv.org/abs/2303.04137
            """,
        )
        db.add(paper)
        db.commit()
        db.refresh(paper)
        return db, gen, project, paper
    except Exception:
        db.close()
        raise


def _create_source_paper_with_title_only_refs():
    db, gen = _db_session_from_app()
    try:
        project = models.Project(name="reference-title-search-test")
        db.add(project)
        db.commit()
        db.refresh(project)

        paper = models.Paper(
            project_id=project.id,
            title="Source Paper Without arXiv IDs",
            pdf_path="",
            status="ready",
            source_type="upload",
            markdown_content="""
            # Source Paper Without arXiv IDs
            Main text.

            References
            [1] Alice Example. Example arXiv Papers. Proceedings of Tests, 2023.
            """,
        )
        db.add(paper)
        db.commit()
        db.refresh(paper)
        return db, gen, project, paper
    except Exception:
        db.close()
        raise


def _close_db(db, gen):
    db.close()
    try:
        next(gen)
    except StopIteration:
        pass


def _fake_arxiv_metadata(arxiv_id: str):
    title = "Example arXiv Paper" if arxiv_id.startswith("2304") else "Another arXiv Paper"
    return ArxivPaperMetadata(
        arxiv_id=arxiv_id,
        title=title,
        authors=["Alice Example"] if arxiv_id.startswith("2304") else ["Bob Example"],
        summary=f"Abstract for {title}",
        published_at=datetime(2023, 4, 26),
        updated_at=datetime(2023, 4, 27),
        categories=["cs.CL", "cs.AI"],
        abs_url=f"https://arxiv.org/abs/{arxiv_id}",
        pdf_url=f"https://arxiv.org/pdf/{arxiv_id}.pdf",
        doi=f"10.48550/arXiv.{arxiv_id}",
        license="http://creativecommons.org/licenses/by/4.0/",
    )


def _mock_arxiv(monkeypatch):
    def fake_get_by_id(self, arxiv_id):
        return _fake_arxiv_metadata(arxiv_id)

    monkeypatch.setattr(ArxivClient, "get_by_id", fake_get_by_id)


def _mock_openalex_title_search(monkeypatch):
    def fake_search_by_title(self, title, max_results=5):
        if title == "Example arXiv Papers":
            return [
                ArxivPaperMetadata(
                    arxiv_id="",
                    title="Example arXiv Paper with Appendix",
                    authors=["Alice Example"],
                    summary="Abstract for title search candidate",
                    published_at=datetime(2023, 4, 26),
                    updated_at=datetime(2023, 4, 27),
                    categories=["cs.CL"],
                    abs_url="https://openalex.org/W123",
                    pdf_url="https://example.org/paper.pdf",
                    doi="10.1234/openalex.example",
                    source="openalex",
                )
            ]
        return []

    monkeypatch.setattr(ScholarlyClient, "search_openalex_by_title", fake_search_by_title)


def _mock_crossref(monkeypatch):
    def fake_get_by_doi(self, doi):
        if doi == "10.1234/example.2024":
            return ArxivPaperMetadata(
                arxiv_id="",
                title="Crossref Example Paper",
                authors=["Dana DOI"],
                summary="Crossref abstract",
                published_at=datetime(2024, 1, 2),
                categories=["Journal of Tests"],
                abs_url="https://doi.org/10.1234/example.2024",
                doi=doi,
                source="crossref",
            )
        return None

    monkeypatch.setattr(ScholarlyClient, "get_crossref_by_doi", fake_get_by_doi)


def _mock_openalex_citing(monkeypatch):
    def fake_search_openalex_citing(self, doi=None, title=None, openalex_id=None, max_results=20):
        return [
            ArxivPaperMetadata(
                arxiv_id="",
                title="New Paper Citing Source",
                authors=["Cora Citation"],
                summary="A paper that cites the source paper.",
                published_at=datetime(2025, 2, 3),
                updated_at=datetime(2025, 2, 4),
                categories=["OpenAlex Test Venue"],
                abs_url="https://openalex.org/W999",
                pdf_url="https://example.org/citing.pdf",
                doi="10.5555/citing.2025",
                source="openalex_citing",
            )
        ]

    monkeypatch.setattr(ScholarlyClient, "search_openalex_citing", fake_search_openalex_citing)


def test_discover_api_creates_parsed_references_and_candidates(monkeypatch):
    _mock_arxiv(monkeypatch)
    db, gen, project, paper = _create_source_paper_with_arxiv_refs()
    try:
        data = discover_reference_candidates(
            project.id,
            paper.id,
            schemas.ReferenceDiscoverRequest(max_references=50, match_by_title=False, include_low_confidence=True),
            db,
        )

        assert data["total_references"] == 2
        assert data["matched_count"] == 2
        assert len(data["candidates"]) == 2
        assert data["candidates"][0]["arxiv_id"] == "2304.13705"
        assert data["candidates"][0]["match_confidence"] >= 0.98
        assert db.query(models.ParsedReference).count() == 2
        assert db.query(models.ReferenceCandidate).count() == 2
    finally:
        _close_db(db, gen)


def test_discover_api_matches_title_only_references_when_enabled(monkeypatch):
    _mock_openalex_title_search(monkeypatch)
    db, gen, project, paper = _create_source_paper_with_title_only_refs()
    try:
        data = discover_reference_candidates(
            project.id,
            paper.id,
            schemas.ReferenceDiscoverRequest(match_by_title=True, include_low_confidence=True),
            db,
        )

        assert data["total_references"] == 1
        assert data["matched_count"] == 1
        assert len(data["candidates"]) == 1
        assert data["candidates"][0]["source"] == "openalex"
        assert data["candidates"][0]["doi"] == "10.1234/openalex.example"
        assert data["candidates"][0]["match_status"] in {"low_confidence", "high_confidence"}
        assert data["candidates"][0]["match_confidence"] >= 0.70
    finally:
        _close_db(db, gen)


def test_discover_api_can_filter_low_confidence_title_matches(monkeypatch):
    _mock_openalex_title_search(monkeypatch)
    db, gen, project, paper = _create_source_paper_with_title_only_refs()
    try:
        data = discover_reference_candidates(
            project.id,
            paper.id,
            schemas.ReferenceDiscoverRequest(match_by_title=True, include_low_confidence=False),
            db,
        )

        assert data["total_references"] == 1
        assert data["matched_count"] == 0
        assert data["candidates"] == []
    finally:
        _close_db(db, gen)


def test_discover_api_matches_doi_with_crossref(monkeypatch):
    _mock_crossref(monkeypatch)
    db, gen = _db_session_from_app()
    try:
        project = models.Project(name="reference-crossref-test")
        db.add(project)
        db.commit()
        db.refresh(project)

        paper = models.Paper(
            project_id=project.id,
            title="Source Paper With DOI Ref",
            pdf_path="",
            status="ready",
            source_type="upload",
            markdown_content="""
            References
            [1] Dana DOI. Crossref Example Paper. doi:10.1234/example.2024
            """,
        )
        db.add(paper)
        db.commit()
        db.refresh(paper)

        data = discover_reference_candidates(project.id, paper.id, schemas.ReferenceDiscoverRequest(), db)

        assert data["matched_count"] == 1
        assert data["candidates"][0]["source"] == "crossref"
        assert data["candidates"][0]["doi"] == "10.1234/example.2024"
        assert data["candidates"][0]["match_status"] == "high_confidence"
    finally:
        _close_db(db, gen)


def test_import_api_metadata_only_creates_paper_edge_and_no_task(monkeypatch):
    _mock_arxiv(monkeypatch)
    db, gen, project, paper = _create_source_paper_with_arxiv_refs()
    try:
        discover = discover_reference_candidates(project.id, paper.id, schemas.ReferenceDiscoverRequest(), db)
        candidate_id = discover["candidates"][0]["id"]

        result = import_reference_candidates(
            project.id,
            paper.id,
            schemas.ReferenceImportRequest(candidate_ids=[candidate_id]),
            db,
        )

        assert result["imported_count"] == 1
        assert result["download_pdf"] is False
        assert result["run_extraction"] is False
        target_id = result["created_paper_ids"][0]

        target = db.get(models.Paper, target_id)
        assert target.source_type == "arxiv"
        assert target.pdf_path == ""
        assert target.status == "needs_review"
        assert db.query(models.ParseTask).filter(models.ParseTask.paper_id == target_id).count() == 0

        edges = list_reference_edges(project.id, paper.id, db)
        assert edges.total == 1
        assert edges.items[0].target_paper_id == target_id
        assert edges.items[0].arxiv_id == "2304.13705"

        graph = ReferenceImportService(db).get_project_reference_graph(project.id)
        assert graph["stats"]["paper_edges"] == 1
        assert any(node["pool_layer"] == "cited" and node["paper_id"] == target_id for node in graph["nodes"])
        assert any(edge["source_id"] == f"paper:{paper.id}" and edge["target_id"] == f"paper:{target_id}" for edge in graph["edges"])
    finally:
        _close_db(db, gen)


def test_discover_citing_candidates_and_import_backward_edge(monkeypatch):
    _mock_openalex_citing(monkeypatch)
    db, gen, project, paper = _create_source_paper_with_arxiv_refs()
    try:
        paper.doi = "10.1234/source.2024"
        db.add(paper)
        db.commit()

        service = ReferenceImportService(db)
        discover = service.discover_citing_papers_for_paper(project.id, paper.id, max_results=10)
        assert discover["matched_count"] == 1
        assert discover["candidates"][0]["source"] == "openalex_citing"

        graph_before = service.get_project_reference_graph(project.id)
        candidate = discover["candidates"][0]
        assert any(
            edge["source_id"] == f"candidate:{candidate['id']}" and edge["target_id"] == f"paper:{paper.id}"
            for edge in graph_before["edges"]
        )

        result = import_reference_candidates(
            project.id,
            paper.id,
            schemas.ReferenceImportRequest(candidate_ids=[candidate["id"]]),
            db,
        )
        citing_paper_id = result["created_paper_ids"][0]
        edge = db.query(models.PaperReferenceEdge).filter(
            models.PaperReferenceEdge.reference_candidate_id == candidate["id"]
        ).first()
        assert edge.source_paper_id == citing_paper_id
        assert edge.target_paper_id == paper.id
        assert edge.source == "backward_citation"

        graph_after = service.get_project_reference_graph(project.id)
        assert any(node["pool_layer"] == "citing" and node["paper_id"] == citing_paper_id for node in graph_after["nodes"])
    finally:
        _close_db(db, gen)


def test_import_api_build_kg_rebuilds_existing_extracted_paper(monkeypatch):
    _mock_arxiv(monkeypatch)
    built_paper_ids = []

    def fake_build_graph_for_paper(self, paper_id):
        built_paper_ids.append(paper_id)

    monkeypatch.setattr(
        "backend.services.kg_builder.KGBuildService.build_graph_for_paper",
        fake_build_graph_for_paper,
    )

    db, gen, project, paper = _create_source_paper_with_arxiv_refs()
    try:
        existing = models.Paper(
            project_id=project.id,
            title="Example arXiv Paper",
            pdf_path="/tmp/example.pdf",
            status="ready",
            source_type="arxiv",
            metadata_json='{"arxiv_id": "2304.13705"}',
        )
        db.add(existing)
        db.commit()
        db.refresh(existing)

        db.add(models.PaperExtraction(
            paper_id=existing.id,
            method_text="Example Method",
            datasets_text="Example Dataset",
            metrics_text="Accuracy 95%",
            confidence="0.8",
        ))
        db.commit()

        discover = discover_reference_candidates(project.id, paper.id, schemas.ReferenceDiscoverRequest(), db)
        candidate_id = discover["candidates"][0]["id"]

        result = import_reference_candidates(
            project.id,
            paper.id,
            schemas.ReferenceImportRequest(candidate_ids=[candidate_id], build_kg=True),
            db,
        )

        assert result["download_pdf"] is True
        assert result["run_extraction"] is True
        assert result["build_kg"] is True
        assert result["reused_paper_ids"] == [existing.id]
        assert result["queued_task_ids"] == []
        assert result["kg_built_paper_ids"] == [existing.id]
        assert result["kg_failed_count"] == 0
        assert built_paper_ids == [existing.id]
    finally:
        _close_db(db, gen)


def test_import_api_deduplicates_same_arxiv_id(monkeypatch):
    _mock_arxiv(monkeypatch)
    db, gen, project, paper = _create_source_paper_with_arxiv_refs()
    try:
        discover = discover_reference_candidates(project.id, paper.id, schemas.ReferenceDiscoverRequest(), db)
        candidate_id = discover["candidates"][0]["id"]

        first = import_reference_candidates(
            project.id,
            paper.id,
            schemas.ReferenceImportRequest(candidate_ids=[candidate_id]),
            db,
        )
        before = db.query(models.Paper).filter(models.Paper.project_id == project.id).count()

        second = import_reference_candidates(
            project.id,
            paper.id,
            schemas.ReferenceImportRequest(candidate_ids=[candidate_id]),
            db,
        )
        after = db.query(models.Paper).filter(models.Paper.project_id == project.id).count()

        assert before == after
        assert second["imported_count"] == 0
        assert second["reused_count"] == 1
        assert second["reused_paper_ids"][0] == first["created_paper_ids"][0]
    finally:
        _close_db(db, gen)


def test_discover_marks_existing_candidate_not_selected_by_default(monkeypatch):
    _mock_arxiv(monkeypatch)
    db, gen, project, paper = _create_source_paper_with_arxiv_refs()
    try:
        discover = discover_reference_candidates(project.id, paper.id, schemas.ReferenceDiscoverRequest(), db)
        candidate_id = discover["candidates"][0]["id"]
        import_reference_candidates(
            project.id,
            paper.id,
            schemas.ReferenceImportRequest(candidate_ids=[candidate_id]),
            db,
        )

        rediscover = discover_reference_candidates(project.id, paper.id, schemas.ReferenceDiscoverRequest(), db)
        existing = [c for c in rediscover["candidates"] if c["arxiv_id"] == "2304.13705"][0]
        assert existing["existing_paper_id"] is not None
        assert existing["is_selected_default"] is False
    finally:
        _close_db(db, gen)
