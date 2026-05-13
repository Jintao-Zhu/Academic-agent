"""LLM 客户端：统一接口层，支持 Qwen/OpenAI 等模型

配置方式：
    export LLM_PROVIDER=qwen  # qwen / openai / mock
    export LLM_API_KEY=sk-xxx
    export LLM_BASE_URL=https://dashscope.aliyuncs.com/compatible-mode/v1
    export LLM_MODEL=qwen-plus
"""
import os
import json
import logging
from typing import Dict, List, Optional
from openai import OpenAI

from backend.agents.extraction_agent import build_extraction_prompt, normalize_scenario
from backend.agents.gap_miner import build_gap_mining_prompt
from backend.models import ProjectScenario

logger = logging.getLogger("structura.llm")

# 环境变量默认值（优先被持久化配置覆盖）
_ENV_PROVIDER = os.getenv("LLM_PROVIDER", "mock")
_ENV_API_KEY = os.getenv("LLM_API_KEY", "")
_ENV_BASE_URL = os.getenv("LLM_BASE_URL", "")
_ENV_MODEL = os.getenv("LLM_MODEL", "qwen-plus")
_ENV_TIMEOUT = int(os.getenv("LLM_TIMEOUT", "30"))
LLM_MAX_RETRIES = int(os.getenv("LLM_MAX_RETRIES", "2"))


def _effective_config() -> dict:
    """读取生效配置：持久化文件优先，其次环境变量。"""
    from backend.services.config_store import load_llm_settings
    saved = load_llm_settings()
    # 只有当持久化文件明确写入了 provider（非空串）时才覆盖环境变量
    provider = saved["provider"] if saved["provider"] else _ENV_PROVIDER
    api_key  = saved["api_key"]  if saved["api_key"]  else _ENV_API_KEY
    base_url = saved["base_url"] if saved["base_url"] else _ENV_BASE_URL
    model    = saved["model"]    if saved["model"]    else _ENV_MODEL
    timeout  = saved["timeout"]  if saved["timeout"]  else _ENV_TIMEOUT
    return {"provider": provider, "api_key": api_key, "base_url": base_url,
            "model": model, "timeout": timeout}


class LLMClient:
    """统一 LLM 调用接口，每次实例化都读取最新配置（支持运行时热更新）。"""

    def __init__(self):
        cfg = _effective_config()
        self.provider = cfg["provider"] or "mock"
        self.model    = cfg["model"]
        self.client   = None
        if self.provider in ["qwen", "openai", "custom"]:
            self.client = OpenAI(
                api_key=cfg["api_key"],
                base_url=cfg["base_url"] if cfg["base_url"] else None,
                timeout=cfg["timeout"],
                max_retries=LLM_MAX_RETRIES,
            )
            logger.info("LLM initialized: provider=%s, model=%s", self.provider, self.model)

    def _call_llm(self, messages: List[Dict], response_format: Optional[Dict] = None) -> str:
        """底层调用，返回文本"""
        if self.provider == "mock":
            return '{"status": "mock_response"}'

        try:
            kwargs = {"model": self.model, "messages": messages}
            if response_format:
                kwargs["response_format"] = response_format

            resp = self.client.chat.completions.create(**kwargs)
            return resp.choices[0].message.content
        except Exception as e:
            logger.error(f"LLM call failed: {e}")
            raise

    def extract_4d(
        self,
        text: str,
        page_texts: list,
        nodes: list,
        scenario: Optional[ProjectScenario] = None,
        context: Optional[Dict] = None,
    ) -> Dict:
        """抽取 Problem/Method/Datasets/Metrics 四维（含图表证据）

        返回新格式：
        {
            "problem": {"summary": str, "evidence": [{"type": ..., ...}]},
            "method": {"summary": str, "evidence": [...]},
            "datasets": {"summary": str, "evidence": [...]},
            "metrics": {"summary": str, "evidence": [...]},
            "raw_llm_output": str,
            "confidence": str,
            "version": str
        }
        """
        current_scenario = normalize_scenario(scenario)
        if self.provider == "mock":
            return self._mock_extract_4d(text, page_texts, nodes, current_scenario, context)

        prompt = self._build_extract_payload(text, page_texts, nodes, current_scenario, context)

        try:
            messages = [{"role": "user", "content": prompt}]
            raw_output = self._call_llm(messages)

            result = self._load_json(raw_output)

            # 确保每个维度有 summary + evidence 结构
            for dim in ["problem", "method", "datasets", "metrics"]:
                if dim not in result:
                    result[dim] = {"summary": "", "evidence": []}
                elif isinstance(result[dim], dict):
                    # 兼容旧格式 {"text": ...} → 转换为新格式
                    if "summary" not in result[dim] and "text" in result[dim]:
                        result[dim] = {
                            "summary": result[dim].get("text", ""),
                            "evidence": [{
                                "type": "text",
                                "page": result[dim].get("page"),
                                "node_id": result[dim].get("node_id"),
                                "quote": result[dim].get("quote", ""),
                            }] if result[dim].get("quote") else [],
                        }
                    if "evidence" not in result[dim]:
                        result[dim]["evidence"] = []

            result["raw_llm_output"] = raw_output[:2000]
            result["confidence"] = "0.8"
            result["version"] = f"v4-{current_scenario.value}"
            return result

        except json.JSONDecodeError as e:
            logger.warning(f"LLM output not valid JSON: {e}")
            return self._fallback_extract_4d(text, page_texts, nodes, raw_output, context)
        except Exception as e:
            logger.error(f"extract_4d failed: {e}")
            return self._fallback_extract_4d(text, page_texts, nodes, str(e), context)

    def analyze_gap(
        self,
        papers_data: List[Dict],
        scenario: Optional[ProjectScenario] = None,
    ) -> Dict:
        """Gap 分析：找出研究空白

        输入：papers_data = [{"title": str, "problem": str, "method": str, ...}, ...]
        返回：{"gaps": [{"title": str, "description": str, "priority": str}], "summary": str}
        """
        current_scenario = normalize_scenario(scenario)
        if self.provider == "mock":
            return {
                "gaps": [
                    {"title": "数据集多样性不足", "description": "现有研究多集中在英文数据集", "priority": "high"},
                    {"title": "实时性能优化", "description": "缺少针对实时场景的优化方法", "priority": "medium"}
                ],
                "summary": f"当前研究主要集中在离线场景，实时性和多语言支持是潜在突破点。场景={current_scenario.value}"
            }

        papers_summary = self._build_matrix_data(papers_data)
        prompt = build_gap_mining_prompt(papers_summary, current_scenario)

        try:
            messages = [{"role": "user", "content": prompt}]
            raw_output = self._call_llm(messages)
            result = self._load_json(raw_output)
            return result
        except Exception as e:
            logger.error(f"analyze_gap failed: {e}")
            return {"gaps": [], "summary": f"分析失败: {str(e)}"}

    def answer_with_sources(self, question: str, sources: List[Dict]) -> str:
        """基于检索到的文档片段回答问题

        输入：
            question: 用户问题
            sources: [{"paper_title": str, "page": int, "content": str, "score": float}, ...]
        返回：str（自然语言回答）
        """
        if self.provider == "mock":
            return f"这是对问题「{question}」的模拟回答。基于 {len(sources)} 条检索结果。"

        context = "\n\n".join([
            f"[文档{i+1}] {s.get('paper_title', 'N/A')} (p{s.get('page', '?')}):\n{s.get('content', '')}"
            for i, s in enumerate(sources[:5])
        ])

        prompt = f"""你是学术助手。请基于以下检索到的文档片段回答用户问题。

用户问题：{question}

相关文档：
{context}

要求：
1. 直接回答问题，引用具体文档
2. 如果文档不足以回答，明确说明
3. 保持客观，不要编造信息"""

        try:
            messages = [{"role": "user", "content": prompt}]
            return self._call_llm(messages)
        except Exception as e:
            logger.error(f"answer_with_sources failed: {e}")
            return f"回答生成失败: {str(e)}"

    def answer_with_evidence_pack(self, question: str, evidence_pack: Dict, question_type: str = "factual_lookup") -> str:
        """基于 evidence pack 的受约束回答。

        约束：
        - 只能引用证据包中的事实与片段
        - 证据不足时必须明确不足
        - 发现冲突时必须指出冲突
        """
        statements = (evidence_pack or {}).get("statements", [])
        passages = (evidence_pack or {}).get("vector_passages", [])

        if self.provider == "mock":
            if not statements and not passages:
                return "当前证据不足，无法确定。"
            return f"这是图谱增强回答（{question_type}）。图谱命中 {len(statements)} 条，向量命中 {len(passages)} 条。"

        prompt = f"""你是学术问答助手。请严格根据 Evidence Pack 回答，不可超出证据自由补充事实。

问题类型: {question_type}
用户问题: {question}

Evidence Pack:
{evidence_pack.get('prompt_context', '')}

强约束规则:
1) 只能使用 Evidence Pack 中出现的论文事实、结果、指标和数据集。
2) 若关键事实证据不足，必须回答“当前证据不足，无法确定”。
3) 若证据中存在冲突，必须显式说明冲突点，不可擅自裁决。
4) 回答中的关键结论尽量标注证据来源（paper/page/node/asset）。
5) 禁止编造未出现在证据包中的具体数值与结论。
"""
        try:
            messages = [{"role": "user", "content": prompt}]
            return self._call_llm(messages)
        except Exception as e:
            logger.error(f"answer_with_evidence_pack failed: {e}")
            return "当前证据不足，无法确定。"

    def answer_with_context_pack(
        self,
        question: str,
        context_pack: Dict,
        evidence_pack: Dict,
        question_type: str = "factual_lookup",
    ) -> str:
        """结合上下文包 + 证据包进行受约束回答。"""
        if self.provider == "mock":
            return (
                f"这是上下文增强回答（{question_type}）。"
                f"记忆命中 {len((context_pack or {}).get('retrieved_memories', []))} 条，"
                f"图谱命中 {len((evidence_pack or {}).get('statements', []))} 条。"
            )

        prompt = f"""你是学术问答助手。请结合 Context Pack 和 Evidence Pack 回答问题。

问题类型: {question_type}
用户问题: {question}

Context Pack:
{(context_pack or {}).get('final_prompt_context', '')}

Evidence Pack:
{(evidence_pack or {}).get('prompt_context', '')}

硬性规则:
1) 事实结论优先依据 Evidence Pack，Context Pack 主要用于任务状态和历史意图。
2) 若关键证据不足，必须明确回答“当前证据不足，无法确定”。
3) 不得重复展开冗余历史聊天原文，优先使用摘要和结构化状态。
4) 若证据冲突，必须指出冲突点。
5) 回答尽量给出可追溯来源（paper/page/node/asset）。
"""
        try:
            messages = [{"role": "user", "content": prompt}]
            return self._call_llm(messages)
        except Exception as e:
            logger.error(f"answer_with_context_pack failed: {e}")
            return "当前证据不足，无法确定。"

    def _mock_extract_4d(
        self,
        text: str,
        page_texts: list,
        nodes: list,
        scenario: ProjectScenario,
        context: Optional[Dict] = None,
    ) -> Dict:
        """Mock 模式：输出新格式 summary+evidence，自动绑定可用的 figure/table 证据"""
        quote = text.strip()[:256]
        first_node_id = nodes[0].id if nodes else None

        text_evidence = {
            'type': 'text',
            'page': 1 if page_texts else None,
            'node_id': first_node_id,
            'quote': quote,
        }

        # 从 context 中收集 figure/table 证据
        figure_evidences = []
        table_evidences = []
        if context:
            for fig in context.get('figure_index', []):
                figure_evidences.append({
                    'type': 'figure',
                    'asset_id': fig['asset_id'],
                    'page': fig.get('page'),
                    'caption': fig.get('caption', ''),
                })
            for tbl in context.get('table_index', []):
                table_evidences.append({
                    'type': 'table',
                    'asset_id': tbl['asset_id'],
                    'page': tbl.get('page'),
                    'caption': tbl.get('caption', ''),
                })

        def make_dim(summary_text, extra_evidence=None):
            ev = [text_evidence]
            if extra_evidence:
                ev.extend(extra_evidence)
            return {'summary': summary_text, 'evidence': ev}

        return {
            'problem': make_dim(f'自动分析中，后续补充（{scenario.value}）'),
            'method': make_dim(
                f'自动分析中，后续补充（{scenario.value}）',
                figure_evidences[:2],
            ),
            'datasets': make_dim(
                f'自动分析中，后续补充（{scenario.value}）',
                table_evidences[:1],
            ),
            'metrics': make_dim(
                f'自动分析中，后续补充（{scenario.value}）',
                table_evidences[1:3],
            ),
            'raw_llm_output': text[:2000],
            'confidence': '0.0',
            'version': 'v4-mock',
        }

    def _build_extract_payload(
        self,
        text: str,
        page_texts: list,
        nodes: list,
        scenario: ProjectScenario,
        context: Optional[Dict] = None,
    ) -> str:
        prompt = build_extraction_prompt(scenario)

        # 如果有富上下文（包含 figures/tables），优先使用
        if context and context.get('text_context'):
            rich_context = context['text_context'][:20000]
            return (
                f"{prompt}\n\n"
                f"论文内容：\n{rich_context}\n\n"
                f"补充全文上下文：\n{text[:4000]}"
            )

        # 回退到旧的纯文本模式
        page_context = []
        for index, page_text in enumerate(page_texts[:6], start=1):
            content = (page_text or "").strip()
            if content:
                page_context.append(f"[PAGE {index}] {content[:600]}")

        node_context = []
        for node in nodes[:12]:
            content = (getattr(node, "content", "") or "").strip()
            if content:
                node_context.append(
                    f"[NODE {getattr(node, 'id', '')}] 标题={getattr(node, 'title', '') or 'untitled'} 内容={content[:500]}"
                )

        page_block = "\n".join(page_context) or "无"
        node_block = "\n".join(node_context) or "无"
        return (
            f"{prompt}\n\n"
            f"页面片段：\n{page_block}\n\n"
            f"章节节点片段：\n{node_block}\n\n"
            f"补充全文上下文：\n{text[:8000]}"
        )

    def _build_matrix_data(self, papers_data: List[Dict]) -> str:
        rows = []
        for index, paper in enumerate(papers_data[:10], start=1):
            rows.append(
                "\n".join([
                    f"论文{index}: {paper.get('title', 'N/A')}",
                    f"Problem: {paper.get('problem', 'N/A')}",
                    f"Method: {paper.get('method', 'N/A')}",
                    f"Datasets: {paper.get('datasets', 'N/A')}",
                    f"Metrics: {paper.get('metrics', 'N/A')}",
                ])
            )
        return "\n\n".join(rows)

    def _load_json(self, raw_output: str) -> Dict:
        cleaned = raw_output.strip()
        if cleaned.startswith("```"):
            cleaned = cleaned.strip("`")
            if cleaned.startswith("json"):
                cleaned = cleaned[4:]
            cleaned = cleaned.strip()
        start = cleaned.find("{")
        end = cleaned.rfind("}")
        if start != -1 and end != -1:
            cleaned = cleaned[start:end + 1]
        return json.loads(cleaned)

    def _fallback_extract_4d(
        self, text: str, page_texts: list, nodes: list,
        error_msg: str, context: Optional[Dict] = None,
    ) -> Dict:
        """失败兜底：输出新格式"""
        default = {
            'summary': f'抽取失败: {error_msg[:100]}',
            'evidence': [],
        }
        return {
            'problem': dict(default),
            'method': dict(default),
            'datasets': dict(default),
            'metrics': dict(default),
            'raw_llm_output': error_msg[:2000],
            'confidence': '0.0',
            'version': 'v4-fallback',
        }
