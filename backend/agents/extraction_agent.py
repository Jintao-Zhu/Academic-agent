from __future__ import annotations

from typing import Union

from backend.models import ProjectScenario

BASE_EXTRACTION_PROMPT = """
你是一个顶尖的学术研究助理。请从以下文献内容中提取 Problem、Method、Datasets、Metrics 四个维度的信息。

输入内容包含三类素材：
- 章节内容（[NODE ...]）：论文正文章节
- 图片（[FIGURE ...]）：论文中的 Figure 及其 caption
- 表格（[TABLE ...]）：论文中的 Table 及其结构化内容

请注意：
1. summary 应为该维度的文字**摘要总结**，必须包含实质性内容（具体数值、方法名、数据集名等），不能只有标题
2. evidence 是支撑该 summary 的多条证据，可以来自正文、图片或表格
3. 对于 text 证据：请提供 page、node_id、quote（原文引用片段）
4. 对于 figure 证据：请提供 asset_id（来自 [FIGURE asset_id=X]）、page、caption
5. 对于 table 证据：请提供 asset_id（来自 [TABLE asset_id=X]）、page、caption，并在 quote 字段中摘录表格中的关键数据行（如 "Cube 77.1±3.8, Pick 63.1±3.7"）
6. 如果某个维度在当前片段中无法确认，summary 留空字符串，evidence 留空数组
7. 不要编造不存在的 asset_id 或 node_id
8. 表格（[TABLE ...]）包含完整数据内容，请仔细阅读表中的数值信息，将关键数据写入 summary 和 evidence
9. 对于 metrics 维度，summary 尽量包含方法名、数据集名、主指标名、数值、评测设置（split/setting）以及是否与 baseline 对比
10. 如果能明确识别出“方法-数据集-指标-数值”组合，请优先写成完整实验事实，不要只写笼统描述
11. 对于 result 型事实，evidence 中优先引用包含数值的表格行或明确给出数值的正文句子

请严格输出如下 JSON：
{
  "problem": {
    "summary": "...",
    "evidence": [
      {"type": "text", "page": 1, "node_id": 18, "quote": "..."}
    ]
  },
  "method": {
    "summary": "...",
    "evidence": [
      {"type": "text", "page": 3, "node_id": 21, "quote": "..."},
      {"type": "figure", "asset_id": 7, "page": 4, "caption": "Figure 2. ..."}
    ]
  },
  "datasets": {
    "summary": "...",
    "evidence": [
      {"type": "table", "asset_id": 12, "page": 6, "caption": "Table 1. ...", "quote": "Cube 77.1±3.8, Pick 63.1±3.7, ..."}
    ]
  },
  "metrics": {
    "summary": "...",
    "evidence": [
      {"type": "table", "asset_id": 15, "page": 8, "caption": "Table 3. ...", "quote": "Overall Avg: 79.7±2.5 (Joint-DP) vs 63.4±2.7 (EE-ACT)"}
    ]
  }
}
""".strip()

SCENARIO_DIRECTIVES = {
    ProjectScenario.review: """
【当前任务重点：文献综述】
- 极度关注 Problem 和 Method。
- Problem：深挖作者指出的现有研究根本缺陷、研究动机与问题定义。
- Method：详细梳理算法的架构流派、理论推导步骤和核心假设。关注架构图（Figure）。
- Datasets/Metrics：如无特异性，可简略概括。
""".strip(),
    ProjectScenario.benchmark: """
【当前任务重点：实验性能对标】
- 极度关注 Datasets 和 Metrics。
- Datasets：必须精确提取数据集名称、样本量、以及是否为特定子集。关注数据统计表格（Table）。
- Metrics：必须提取具体基线、指标名称以及提升的具体数值。关注性能对比表格（Table）。
- 若 Method 描述过长，请精简至核心创新模块名称即可。
""".strip(),
    ProjectScenario.gap: """
【当前任务重点：寻找研究空白】
- 重点寻找局限性、妥协、假设前提和尚未解决的边界情况。
- 请特别留意摘要末尾、Conclusion、Limitations、Future Work 章节中的转折和保留意见。
- 如果发现 However、Limitation、Future Work 等信号句，请优先将其作为 quote。
""".strip(),
    ProjectScenario.general: """
【当前任务重点：通用特征提取】
- 请均衡提取四个维度的核心信息，保持客观、克制，不要过度发散。
- 如果论文包含实验结果表格，请在 metrics 的 evidence 中引用。
- 如果论文包含架构图，请在 method 的 evidence 中引用。
""".strip(),
}


def normalize_scenario(scenario: Union[ProjectScenario, str, None]) -> ProjectScenario:
    if isinstance(scenario, ProjectScenario):
        return scenario
    if isinstance(scenario, str):
        try:
            return ProjectScenario(scenario)
        except ValueError:
            return ProjectScenario.general
    return ProjectScenario.general


def build_extraction_prompt(scenario: Union[ProjectScenario, str, None]) -> str:
    current = normalize_scenario(scenario)
    directive = SCENARIO_DIRECTIVES.get(current, SCENARIO_DIRECTIVES[ProjectScenario.general])
    return f"{BASE_EXTRACTION_PROMPT}\n\n{directive}"
