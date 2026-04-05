"""Vision 分析服务：用多模态模型分析论文中的 Figure。

当 caption 不够时，让 vision 模型直接看图，输出：
- visual_summary: 图片内容的文字描述
- detected_labels: 检测到的关键标签列表
- figure_role: architecture / pipeline / qualitative_result / chart / diagram / other
"""
import base64
import json
import logging
import os
from pathlib import Path
from typing import Dict, List, Optional

from backend.services.config_store import load_llm_settings

logger = logging.getLogger("structura.vision")

FIGURE_ROLES = [
    "architecture",       # 模型/系统架构图
    "pipeline",          # 流程/流水线图
    "qualitative_result", # 定性结果可视化
    "chart",             # 统计图表 (bar/line/scatter)
    "diagram",           # 通用示意图
    "other",             # 其他
]

VISION_PROMPT = """请分析这张学术论文中的图片，输出以下 JSON：

{
  "visual_summary": "用 2-4 句话描述图片内容和核心信息",
  "detected_labels": ["标签1", "标签2", ...],
  "figure_role": "architecture | pipeline | qualitative_result | chart | diagram | other"
}

figure_role 取值说明：
- architecture: 模型/系统架构图（如神经网络结构、系统组件图）
- pipeline: 流程/流水线示意图（如数据处理流程、训练步骤）
- qualitative_result: 定性实验结果可视化（如图像生成对比、检测结果展示）
- chart: 统计图表（如折线图、柱状图、散点图）
- diagram: 通用示意图（如概念关系图、分类树）
- other: 其他

detected_labels 应包括图中出现的：模块名称、箭头标注、坐标轴名称、图例等关键文字。

如果图片还附带了已知的 caption，请结合 caption 进行更准确的分析。

请严格输出 JSON，不要附加其他文字。""".strip()


def _encode_image_base64(file_path: str) -> Optional[str]:
    """将图片文件编码为 base64 字符串"""
    path = Path(file_path)
    if not path.exists():
        logger.warning("Image file not found: %s", file_path)
        return None
    try:
        data = path.read_bytes()
        return base64.b64encode(data).decode("utf-8")
    except Exception as e:
        logger.error("Failed to read image %s: %s", file_path, e)
        return None


def _guess_mime_type(file_path: str) -> str:
    """根据扩展名推断 MIME 类型"""
    ext = Path(file_path).suffix.lower()
    return {
        ".png": "image/png",
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".gif": "image/gif",
        ".webp": "image/webp",
        ".bmp": "image/bmp",
    }.get(ext, "image/png")


class VisionService:
    """Vision 分析服务：调用多模态 LLM 分析图片"""

    def __init__(self):
        cfg = load_llm_settings()
        self.provider = cfg.get("provider", "mock")
        self.vision_model = cfg.get("vision_model", "")
        self.client = None

        if self.provider in ("qwen", "openai", "custom") and self.vision_model:
            from openai import OpenAI
            self.client = OpenAI(
                api_key=cfg.get("api_key", ""),
                base_url=cfg.get("base_url") or None,
                timeout=cfg.get("timeout", 60),
                max_retries=2,
            )
            logger.info("VisionService initialized: provider=%s model=%s",
                         self.provider, self.vision_model)

    def analyze_figure(
        self,
        file_path: str,
        caption: Optional[str] = None,
    ) -> Dict:
        """分析单张图片

        Args:
            file_path: 图片文件路径
            caption: 已知的 caption（可选，辅助理解）

        Returns:
            {
                "visual_summary": str,
                "detected_labels": [str],
                "figure_role": str,
            }
        """
        if not self.client or not self.vision_model:
            return self._mock_analyze(file_path, caption)

        img_b64 = _encode_image_base64(file_path)
        if not img_b64:
            return self._empty_result("图片文件无法读取")

        mime = _guess_mime_type(file_path)
        prompt_text = VISION_PROMPT
        if caption:
            prompt_text += f"\n\n已知 Caption：{caption}"

        messages = [
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": prompt_text},
                    {
                        "type": "image_url",
                        "image_url": {
                            "url": f"data:{mime};base64,{img_b64}",
                        },
                    },
                ],
            }
        ]

        try:
            resp = self.client.chat.completions.create(
                model=self.vision_model,
                messages=messages,
            )
            raw = resp.choices[0].message.content
            result = self._parse_json(raw)
            result["raw_output"] = raw[:2000]
            return result
        except Exception as e:
            logger.error("Vision API call failed: %s", e)
            return self._empty_result(str(e))

    def analyze_figures_batch(
        self,
        assets: List[Dict],
    ) -> List[Dict]:
        """批量分析多张图片

        Args:
            assets: [{"file_path": str, "caption": str, "asset_id": int}, ...]

        Returns:
            [{"asset_id": int, "visual_summary": str, ...}, ...]
        """
        results = []
        for a in assets:
            fpath = a.get("file_path", "")
            cap = a.get("caption")
            aid = a.get("asset_id")
            result = self.analyze_figure(fpath, caption=cap)
            result["asset_id"] = aid
            results.append(result)
        return results

    def _mock_analyze(self, file_path: str, caption: Optional[str] = None) -> Dict:
        """Mock 模式：基于 caption 猜测角色"""
        cap_lower = (caption or "").lower()
        if any(k in cap_lower for k in ("architecture", "framework", "network", "model")):
            role = "architecture"
        elif any(k in cap_lower for k in ("pipeline", "flow", "process", "workflow")):
            role = "pipeline"
        elif any(k in cap_lower for k in ("result", "comparison", "qualitative", "visual")):
            role = "qualitative_result"
        elif any(k in cap_lower for k in ("chart", "plot", "curve", "bar", "histogram")):
            role = "chart"
        elif any(k in cap_lower for k in ("diagram", "illustration", "schema")):
            role = "diagram"
        else:
            role = "other"

        return {
            "visual_summary": f"[Mock] 图片分析占位 — caption: {caption or '无'}",
            "detected_labels": ["mock_label_1", "mock_label_2"],
            "figure_role": role,
        }

    def _parse_json(self, raw: str) -> Dict:
        """从 LLM 输出中提取 JSON"""
        cleaned = raw.strip()
        if cleaned.startswith("```"):
            cleaned = cleaned.strip("`")
            if cleaned.startswith("json"):
                cleaned = cleaned[4:]
            cleaned = cleaned.strip()
        start = cleaned.find("{")
        end = cleaned.rfind("}")
        if start != -1 and end != -1:
            cleaned = cleaned[start:end + 1]
        try:
            data = json.loads(cleaned)
        except json.JSONDecodeError:
            return self._empty_result("JSON parse failed")

        # 校验/规范化
        summary = data.get("visual_summary", "")
        labels = data.get("detected_labels", [])
        role = data.get("figure_role", "other")
        if role not in FIGURE_ROLES:
            role = "other"
        if not isinstance(labels, list):
            labels = []

        return {
            "visual_summary": summary,
            "detected_labels": labels,
            "figure_role": role,
        }

    def _empty_result(self, msg: str = "") -> Dict:
        return {
            "visual_summary": f"分析失败: {msg}" if msg else "",
            "detected_labels": [],
            "figure_role": "other",
        }
