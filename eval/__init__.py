"""
Academic Agent Evaluation Pipeline
内部 AI 系统质量评测框架

核心模块：
  - golden_dataset.json: 黄金评测集 (10-20 篇标注论文 + Ground Truth)
  - metrics.py: 评测指标定义 (ExtractionScore, RAGMetrics 等)
  - run_eval.py: 自动化评测脚本
  - error_patterns.md: 错误模式库 & 修复指南
  - config.py: 评测配置 (阈值、质量等级等)

使用方式：
  # 快速评测 (本地开发)
  python eval/run_eval.py --mode quick
  
  # 完整评测 (上线前)
  python eval/run_eval.py --mode full --output json
  
  # 仅评测 4D 抽取
  python eval/run_eval.py --mode extraction

更多信息: eval/README.md
"""

__version__ = "1.0.0"
__author__ = "Academic Agent Team"

from .metrics import (
    ExtractionScore,
    ExtractionMetrics,
    RAGMetrics,
    GapAnalysisMetrics,
    SystemEvaluationReport,
    DimensionType,
)

__all__ = [
    "ExtractionScore",
    "ExtractionMetrics",
    "RAGMetrics",
    "GapAnalysisMetrics",
    "SystemEvaluationReport",
    "DimensionType",
]
