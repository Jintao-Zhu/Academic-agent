"""抽取上下文构建器：收集正文、asset caption、table markdown，组织成 LLM prompt 上下文。"""
import json
import logging
from typing import List, Dict, Optional

logger = logging.getLogger("structura.extraction_context_builder")


class ExtractionContextBuilder:
    """为 4D 抽取构建富上下文，包含文本节点 + figure captions + table 结构化数据。"""

    @staticmethod
    def build(
        nodes: list,
        assets: list,
        page_texts: Optional[List[str]] = None,
    ) -> Dict:
        """构建抽取上下文。

        Args:
            nodes: DocumentNode ORM 对象列表
            assets: Asset ORM 对象列表
            page_texts: 按页号的纯文本列表（可选辅助）

        Returns:
            {
                "text_context": str,       # 给 LLM 的完整文本块
                "figure_index": [...],      # figure 元数据，用于后处理匹配
                "table_index": [...],       # table 元数据
                "node_map": {node_id: {...}}
            }
        """
        # --- A. 文本节点 ---
        node_blocks = []
        node_map = {}
        for n in nodes:
            nid = getattr(n, 'id', None)
            title = getattr(n, 'title', '') or ''
            content = getattr(n, 'content', '') or ''
            if not content.strip():
                continue
            node_map[nid] = {
                'title': title,
                'order_index': getattr(n, 'order_index', 0),
            }
            node_blocks.append(
                f"[NODE {nid}] 标题={title}\n{content[:800]}"
            )

        # --- B. Figures ---
        figure_index = []
        figure_blocks = []
        for a in assets:
            if getattr(a, 'asset_type', '') != 'figure':
                continue
            aid = getattr(a, 'id', None)
            page = getattr(a, 'page', None)
            caption = getattr(a, 'caption', None) or ''
            node_id = getattr(a, 'node_id', None)
            visual_summary = getattr(a, 'visual_summary', None) or ''
            figure_role = getattr(a, 'figure_role', None) or ''
            ocr_text = getattr(a, 'ocr_text', None) or ''

            if not caption and not visual_summary:
                continue
            figure_index.append({
                'asset_id': aid,
                'page': page,
                'caption': caption,
                'node_id': node_id,
                'visual_summary': visual_summary,
                'figure_role': figure_role,
            })
            parts = [f"[FIGURE asset_id={aid} page={page}]"]
            if caption:
                parts.append(f"Caption: {caption}")
            if figure_role:
                parts.append(f"Role: {figure_role}")
            if visual_summary:
                parts.append(f"Vision: {visual_summary[:300]}")
            if ocr_text:
                parts.append(f"OCR: {ocr_text[:200]}")
            figure_blocks.append(" ".join(parts))

        # --- C. Tables ---
        table_index = []
        table_blocks = []
        for a in assets:
            if getattr(a, 'asset_type', '') != 'table':
                continue
            aid = getattr(a, 'id', None)
            page = getattr(a, 'page', None)
            caption = getattr(a, 'caption', None) or ''
            node_id = getattr(a, 'node_id', None)
            structured = getattr(a, 'structured_content_json', None)
            ocr_text = getattr(a, 'ocr_text', None) or ''
            raw_text = getattr(a, 'raw_text', None) or ''
            markdown = ''
            if structured:
                try:
                    sc = json.loads(structured)
                    markdown = sc.get('markdown', '')
                except (json.JSONDecodeError, TypeError):
                    pass
            # 回退优先级: structured markdown → OCR 文本 → raw_text
            if not markdown and ocr_text:
                markdown = ocr_text[:600]
            if not markdown and raw_text:
                markdown = raw_text[:800]
            table_index.append({
                'asset_id': aid,
                'page': page,
                'caption': caption,
                'node_id': node_id,
                'markdown': markdown,
            })
            block_parts = [f"[TABLE asset_id={aid} page={page}]"]
            if caption:
                block_parts.append(caption)
            if markdown:
                block_parts.append(markdown[:800])
            table_blocks.append("\n".join(block_parts))

        # --- 合成 ---
        parts = []
        if node_blocks:
            parts.append("=== 章节内容 ===")
            parts.append("\n\n".join(node_blocks[:15]))
        if figure_blocks:
            parts.append("\n=== 图片 (Figure) ===")
            parts.append("\n".join(figure_blocks))
        if table_blocks:
            parts.append("\n=== 表格 (Table) ===")
            parts.append("\n\n".join(table_blocks))

        text_context = "\n\n".join(parts)

        logger.info(
            "ExtractionContext: %d nodes, %d figures, %d tables, %d chars",
            len(node_blocks), len(figure_blocks), len(table_blocks), len(text_context),
        )

        return {
            'text_context': text_context,
            'figure_index': figure_index,
            'table_index': table_index,
            'node_map': node_map,
        }
