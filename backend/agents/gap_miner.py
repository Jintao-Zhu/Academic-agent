from __future__ import annotations

from typing import Union

from backend.agents.extraction_agent import normalize_scenario
from backend.models import ProjectScenario


def build_gap_mining_prompt(matrix_data: str, scenario: Union[ProjectScenario, str, None]) -> str:
    current = normalize_scenario(scenario)
    base_prompt = f"以下是基于多篇文献生成的结构化对比矩阵：\n{matrix_data}\n\n"

    task_prompts = {
        ProjectScenario.review: """
请从【宏观研究方向归纳】的视角分析上述矩阵：
1. 总结这些文献在演进过程中的主流技术路线变迁。
2. 指出当前整个学术界在该问题上普遍忽视的盲区。
""".strip(),
        ProjectScenario.benchmark: """
请从【评测覆盖不足与公平性】的视角分析上述矩阵：
1. 对比各篇文献使用的 Datasets，指出是否缺乏跨域泛化性测试。
2. 对比 Metrics，指出当前评估标准是否有缺失，例如只看 Accuracy 而不看 Latency、显存占用或鲁棒性。
""".strip(),
        ProjectScenario.gap: """
请从【微观潜在创新切入点】的视角分析上述矩阵：
1. 针对文献之间互补但未融合的问题，提出一种可能的创新组合思路。
2. 罗列出 3 个目前这批文献都绕开了、且具备较高研究价值的待解决问题。
""".strip(),
        ProjectScenario.general: """
请综合分析矩阵中的差异，指出这批文献的局限性、空白点和后续可探索方向。
""".strip(),
    }

    directive = task_prompts.get(current, task_prompts[ProjectScenario.general])
    return (
        base_prompt
        + directive
        + "\n请务必引用矩阵中的具体内容作为事实支撑（Evidence），并以 JSON 返回 gaps 与 summary。"
    )
