"""测试 LLM 客户端"""
import pytest
from backend.services.llm_client import LLMClient


@pytest.fixture(autouse=True)
def force_mock_llm(monkeypatch):
    """隔离本机 llm_settings.json，保证单元测试不受用户配置影响。"""
    from backend.services import config_store

    monkeypatch.setenv("LLM_PROVIDER", "mock")
    monkeypatch.setattr(config_store, "load_llm_settings", lambda: {
        "provider": "",
        "api_key": "",
        "base_url": "",
        "model": "qwen-plus",
        "vision_model": "",
        "timeout": 30,
    })


def test_extract_4d_mock():
    """测试 Mock 模式的 4D 抽取"""
    llm = LLMClient()
    assert llm.provider == "mock"

    result = llm.extract_4d("This is a test paper about deep learning.", [], [])

    assert "problem" in result
    assert "method" in result
    assert "datasets" in result
    assert "metrics" in result
    assert result["version"] == "v4-mock"
    assert result["confidence"] == "0.0"


def test_analyze_gap_mock():
    """测试 Mock 模式的 Gap 分析"""
    llm = LLMClient()

    papers_data = [
        {"title": "Paper 1", "problem": "Classification", "method": "CNN"},
        {"title": "Paper 2", "problem": "Detection", "method": "YOLO"},
    ]

    result = llm.analyze_gap(papers_data)

    assert "gaps" in result
    assert "summary" in result
    assert isinstance(result["gaps"], list)
    assert len(result["gaps"]) > 0


def test_answer_with_sources_mock():
    """测试 Mock 模式的 RAG 回答"""
    llm = LLMClient()

    sources = [
        {"paper_title": "Paper A", "page": 3, "content": "Deep learning is...", "score": 0.95},
        {"paper_title": "Paper B", "page": 5, "content": "Neural networks...", "score": 0.87},
    ]

    answer = llm.answer_with_sources("What is deep learning?", sources)

    assert isinstance(answer, str)
    assert len(answer) > 0
    assert "2" in answer  # 应该提到2条检索结果
