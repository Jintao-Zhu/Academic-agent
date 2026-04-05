"""
评测指标定义模块
用于量化系统的抽取准确性、溯源精准度、防幻觉能力等
"""

from dataclasses import dataclass
from typing import Dict, List, Any
from enum import Enum


class DimensionType(Enum):
    """4D 维度类型"""
    PROBLEM = "problem"
    METHOD = "method"
    DATASETS = "datasets"
    METRICS = "metrics"


@dataclass
class ExtractionScore:
    """单个维度的提取评分"""
    dimension: DimensionType
    accuracy: float  # 0-1，内容准确性
    provenance_precision: float  # 0-1，溯源精准度（页码、node_id）
    quote_exactness: float  # 0-1，原文准确性（防幻觉）
    confidence: str  # "high", "medium", "low"
    notes: str = ""

    @property
    def overall_score(self) -> float:
        """综合评分 (加权)"""
        return (
            self.accuracy * 0.5 +
            self.provenance_precision * 0.3 +
            self.quote_exactness * 0.2
        )


@dataclass
class ExtractionMetrics:
    """整篇论文的抽取质量评估"""
    paper_id: str
    paper_title: str
    dimension_scores: Dict[DimensionType, ExtractionScore]

    @property
    def average_accuracy(self) -> float:
        """平均准确率"""
        if not self.dimension_scores:
            return 0.0
        return sum(s.accuracy for s in self.dimension_scores.values()) / len(self.dimension_scores)

    @property
    def average_provenance_precision(self) -> float:
        """平均溯源精准度"""
        if not self.dimension_scores:
            return 0.0
        return sum(s.provenance_precision for s in self.dimension_scores.values()) / len(self.dimension_scores)

    @property
    def average_quote_exactness(self) -> float:
        """平均原文准确性"""
        if not self.dimension_scores:
            return 0.0
        return sum(s.quote_exactness for s in self.dimension_scores.values()) / len(self.dimension_scores)

    @property
    def overall_score(self) -> float:
        """论文总体评分"""
        if not self.dimension_scores:
            return 0.0
        return sum(s.overall_score for s in self.dimension_scores.values()) / len(self.dimension_scores)


@dataclass
class RAGMetrics:
    """RAG 系统的质量评估"""
    qa_pair_id: str
    question: str
    
    # RAG 三元组指标
    context_relevance: float  # 0-1，检索器的精准度（召回是否包含必需信息）
    groundedness: float  # 0-1，防幻觉评分（答案是否100%源于检索文本）
    answer_relevance: float  # 0-1，回答相关性（是否真的解决了问题）
    
    retrieved_chunks: List[str] = None
    ground_truth_answer: str = ""
    system_answer: str = ""
    notes: str = ""

    @property
    def overall_score(self) -> float:
        """RAG 综合评分"""
        return (
            self.context_relevance * 0.3 +
            self.groundedness * 0.5 +  # 防幻觉权重最高
            self.answer_relevance * 0.2
        )


@dataclass
class GapAnalysisMetrics:
    """Gap 分析的质量评估"""
    gap_id: str
    gap_title: str
    
    # Gap 特有指标
    evidence_support_rate: float  # 0-1，提出的 Gap 是否在论文中有明确暗示
    specificity: float  # 0-1，Gap 是否具体而非空泛
    actionability: float  # 0-1，Gap 是否可转化为具体的研究方向
    
    ground_truth_gaps: List[str] = None
    system_gaps: List[str] = None
    supporting_evidence: List[Dict] = None
    notes: str = ""

    @property
    def overall_score(self) -> float:
        """Gap 综合评分"""
        return (
            self.evidence_support_rate * 0.4 +
            self.specificity * 0.3 +
            self.actionability * 0.3
        )


@dataclass
class SystemEvaluationReport:
    """整个系统的评测报告"""
    dataset_version: str
    total_papers_tested: int
    extraction_metrics: List[ExtractionMetrics]
    rag_metrics: List[RAGMetrics]
    gap_metrics: List[GapAnalysisMetrics]

    @property
    def avg_extraction_score(self) -> float:
        """平均提取准确率"""
        if not self.extraction_metrics:
            return 0.0
        return sum(m.overall_score for m in self.extraction_metrics) / len(self.extraction_metrics)

    @property
    def avg_rag_score(self) -> float:
        """平均 RAG 评分"""
        if not self.rag_metrics:
            return 0.0
        return sum(m.overall_score for m in self.rag_metrics) / len(self.rag_metrics)

    @property
    def avg_gap_score(self) -> float:
        """平均 Gap 评分"""
        if not self.gap_metrics:
            return 0.0
        return sum(m.overall_score for m in self.gap_metrics) / len(self.gap_metrics)

    @property
    def system_overall_score(self) -> float:
        """系统总体评分"""
        scores = []
        if self.extraction_metrics:
            scores.append(self.avg_extraction_score)
        if self.rag_metrics:
            scores.append(self.avg_rag_score)
        if self.gap_metrics:
            scores.append(self.avg_gap_score)
        
        if not scores:
            return 0.0
        return sum(scores) / len(scores)

    def quality_level(self) -> str:
        """系统质量等级"""
        score = self.system_overall_score
        if score >= 0.85:
            return "🟢 生产级 (Production-Ready)"
        elif score >= 0.70:
            return "🟡 测试级 (Beta)"
        elif score >= 0.50:
            return "🔴 开发级 (Alpha)"
        else:
            return "❌ 原型级 (Prototype)"
