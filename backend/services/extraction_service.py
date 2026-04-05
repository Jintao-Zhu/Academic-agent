from .llm_client import LLMClient
from .extraction_context_builder import ExtractionContextBuilder
from backend.models import ProjectScenario


class ExtractionService:
    """抽取 Problem/Method/Datasets/Metrics 四维（含图表证据）"""

    def __init__(self):
        self.llm = LLMClient()

    def extract(
        self,
        text: str,
        page_texts: list = None,
        nodes: list = None,
        scenario: ProjectScenario = ProjectScenario.general,
        assets: list = None,
    ):
        """执行 4D 抽取。

        Args:
            text: 全文文本
            page_texts: 按页号文本列表
            nodes: DocumentNode ORM 对象列表
            scenario: 项目场景
            assets: Asset ORM 对象列表（包含 figure/table）

        Returns:
            新格式:
            {
                "problem": {"summary": str, "evidence": [...]},
                "method": {"summary": str, "evidence": [...]},
                "datasets": {"summary": str, "evidence": [...]},
                "metrics": {"summary": str, "evidence": [...]},
                "raw_llm_output": str,
                "confidence": str,
                "version": str,
            }
        """
        # 构建富上下文
        ctx = ExtractionContextBuilder.build(
            nodes=nodes or [],
            assets=assets or [],
            page_texts=page_texts,
        )

        return self.llm.extract_4d(
            text,
            page_texts or [],
            nodes or [],
            scenario,
            context=ctx,
        )
