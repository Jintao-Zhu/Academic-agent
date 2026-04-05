"""
评测系统配置
"""

# 黄金评测集配置
GOLDEN_DATASET_PATH = "eval/golden_dataset.json"

# LLM 评测官配置（用于防幻觉判断）
EVAL_LLM_CONFIG = {
    "model": "claude-3-haiku-20240307",  # 轻量级，适合评测
    "temperature": 0.0,  # 判断要求一致性
    "max_tokens": 100,
}

# 评测阈值配置
THRESHOLDS = {
    "extraction": {
        "accuracy": 0.75,  # 准确率最低要求
        "provenance_precision": 0.90,  # 溯源精准度
        "quote_exactness": 0.85,  # 原文准确性（防幻觉）
    },
    "rag": {
        "context_relevance": 0.80,  # 检索相关性
        "groundedness": 0.85,  # 防幻觉
        "answer_relevance": 0.75,  # 回答相关性
    },
    "gap_analysis": {
        "evidence_support_rate": 0.80,  # 支撑度
        "specificity": 0.75,  # 具体性
        "actionability": 0.70,  # 可行性
    }
}

# 质量等级划分
QUALITY_LEVELS = {
    "production": (0.85, 1.0),  # 生产级：总分 85% 以上
    "beta": (0.70, 0.85),       # 测试级：70-85%
    "alpha": (0.50, 0.70),      # 开发级：50-70%
    "prototype": (0.0, 0.50),   # 原型级：50%以下
}

# 评测模式配置
EVALUATION_MODES = {
    "quick": {
        "description": "快速评测（用于本地开发调试）",
        "num_papers": 3,
        "modules": ["extraction", "rag"],
        "timeout_minutes": 5,
    },
    "full": {
        "description": "完整评测（所有黄金集）",
        "num_papers": None,  # 全部
        "modules": ["extraction", "rag", "gap"],
        "timeout_minutes": 30,
    },
    "extraction": {
        "description": "仅评测 4D 抽取",
        "num_papers": None,
        "modules": ["extraction"],
        "timeout_minutes": 15,
    },
    "rag": {
        "description": "仅评测 RAG 系统",
        "num_papers": None,
        "modules": ["rag"],
        "timeout_minutes": 15,
    },
    "ci": {
        "description": "CI/CD 集成模式（严格模式）",
        "num_papers": 5,
        "modules": ["extraction", "rag"],
        "timeout_minutes": 10,
        "strict": True,  # 任何指标不达标就失败
        "min_score": 0.80,  # 整体评分最低要求
    }
}

# 错误分类配置
ERROR_PATTERNS = {
    "extraction_accuracy_low": {
        "severity": "high",
        "description": "提取准确率过低",
        "auto_notify": True,
    },
    "quote_hallucination": {
        "severity": "critical",
        "description": "严重幻觉：Quote 不在原文中",
        "auto_notify": True,
    },
    "provenance_mismatch": {
        "severity": "medium",
        "description": "页码或节点 ID 不匹配",
        "auto_notify": False,
    },
    "rag_hallucination": {
        "severity": "critical",
        "description": "RAG 幻觉：答案超出检索范围",
        "auto_notify": True,
    },
    "retrieval_failure": {
        "severity": "high",
        "description": "检索失败：未找到必需的文本",
        "auto_notify": True,
    },
}

# 报告输出配置
REPORT_CONFIG = {
    "formats": ["json", "csv", "html"],  # 支持的输出格式
    "output_dir": "eval/reports",  # 报告输出目录
    "keep_last_n": 10,  # 保留最近 N 个报告
    "auto_upload_to_dashboard": False,  # 是否上传到监控面板
}

# 性能基准线（与历史对比）
PERFORMANCE_BASELINE = {
    "extraction_accuracy": 0.82,  # 上个版本的准确率
    "rag_groundedness": 0.87,     # 上个版本的防幻觉率
    "system_overall": 0.84,       # 上个版本的整体评分
}

# 如果本次评测的任何指标比基准线下降超过 5%，发送警告
REGRESSION_THRESHOLD = 0.05  # 5% 下降就算回归
