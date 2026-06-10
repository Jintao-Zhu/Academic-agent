"""测试共享 fixtures"""
import os
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

# 使用内存数据库，每次测试独立
TEST_DB_URL = "sqlite:///./test_structura.db"

from backend.database import Base, get_db
from backend.main import app


UNIT_TEST_FILES = {
    "test_arxiv_client.py",
    "test_citation_matcher.py",
    "test_llm_client.py",
    "test_reference_parser.py",
    "test_scholarly_client.py",
}

INTEGRATION_TEST_FILES = {
    "test_context_memory.py",
    "test_kg_mvp.py",
    "test_parse_pipeline.py",
    "test_rag_api.py",
    "test_reference_import_api.py",
    "test_report_api.py",
}

SLOW_TEST_FILES = {
    "test_matrix_api.py",
    "test_parse_pipeline.py",
    "test_report_api.py",
}


def pytest_collection_modifyitems(config, items):
    """按文件名自动给现有测试分层，避免每个用例重复写 marker。"""
    for item in items:
        filename = os.path.basename(str(item.fspath))
        if filename in UNIT_TEST_FILES:
            item.add_marker(pytest.mark.unit)
        elif filename in INTEGRATION_TEST_FILES:
            item.add_marker(pytest.mark.integration)
        else:
            item.add_marker(pytest.mark.api)

        if filename in SLOW_TEST_FILES:
            item.add_marker(pytest.mark.slow)


@pytest.fixture(autouse=True)
def test_db():
    engine = create_engine(TEST_DB_URL, connect_args={"check_same_thread": False})
    TestSession = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine)

    def override_get_db():
        db = TestSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    yield
    app.dependency_overrides.clear()
    Base.metadata.drop_all(bind=engine)
    engine.dispose()
    if os.path.exists("test_structura.db"):
        os.remove("test_structura.db")


@pytest.fixture
def client():
    return TestClient(app)


@pytest.fixture
def project_id(client):
    r = client.post("/api/projects/", json={"name": "test_project"})
    return r.json()["id"]


@pytest.fixture
def dummy_pdf(tmp_path):
    """生成一个最小合法 PDF 文件"""
    pdf_path = tmp_path / "test.pdf"
    pdf_path.write_bytes(
        b"%PDF-1.4\n1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj\n"
        b"2 0 obj<</Type/Pages/Kids[3 0 R]/Count 1>>endobj\n"
        b"3 0 obj<</Type/Page/Parent 2 0 R/MediaBox[0 0 612 792]>>endobj\n"
        b"xref\n0 4\n0000000000 65535 f \n"
        b"trailer<</Size 4/Root 1 0 R>>\nstartxref\n0\n%%EOF"
    )
    return str(pdf_path)


@pytest.fixture
def uploaded_paper(client, project_id, dummy_pdf):
    with open(dummy_pdf, "rb") as f:
        r = client.post(
            "/api/papers/upload",
            data={"project_id": project_id},
            files={"file": ("test.pdf", f, "application/pdf")},
        )
    return r.json()


@pytest.fixture
def parsed_paper(client, uploaded_paper):
    paper_id = uploaded_paper["id"]
    client.post(f"/api/papers/{paper_id}/parse")
    return uploaded_paper


@pytest.fixture
def paper_with_nodes(client, project_id, dummy_pdf):
    """上传论文并手动注入有内容的文档节点（不依赖 PDF 文本提取）"""
    with open(dummy_pdf, "rb") as f:
        r = client.post(
            "/api/papers/upload",
            data={"project_id": project_id},
            files={"file": ("test.pdf", f, "application/pdf")},
        )
    paper = r.json()
    paper_id = paper["id"]

    # 通过 API 依赖注入获取 db session
    from backend.main import app as _app
    from backend.database import get_db as _get_db
    override = _app.dependency_overrides.get(_get_db)
    if override:
        gen = override()
        db = next(gen)
    else:
        from backend.database import SessionLocal
        db = SessionLocal()

    try:
        from backend.models import DocumentNode, Paper
        # 更新论文状态
        p = db.query(Paper).filter(Paper.id == paper_id).first()
        p.status = "ready"
        db.add(p)

        contents = [
            "This paper studies reinforcement learning methods for robotics control.",
            "We propose a novel approach using deep Q-networks with experience replay.",
            "Experiments were conducted on OpenAI Gym environments including CartPole.",
            "Our method achieves 95% success rate compared to 80% baseline.",
            "References\n[1] Mnih et al. 2015. Human-level control.\n[2] Silver et al. 2016. Mastering Go.",
        ]
        for i, content in enumerate(contents):
            node = DocumentNode(
                paper_id=paper_id, level=1, order_index=i,
                title=None, content=content,
            )
            db.add(node)
        db.commit()
    finally:
        if not override:
            db.close()

    return paper
