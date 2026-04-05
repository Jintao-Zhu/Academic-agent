import hashlib
import json
import logging
import os
import re
from typing import List, Dict, Optional, Tuple

logger = logging.getLogger("structura.asset_extractor")

IMAGE_DIR = "workspace/images"
# 最小图片尺寸（像素），过滤 icon / 装饰
MIN_WIDTH = 100
MIN_HEIGHT = 80

# Caption 正则：Figure 1, Fig. 2, Table 3 等
_CAPTION_RE = re.compile(
    r'((?:Figure|Fig\.|Table)\s+\d+[.:]\s*.{5,200})',
    re.IGNORECASE,
)
# 仅标签：用于判断类型
_LABEL_RE = re.compile(
    r'(Figure|Fig\.|Table)\s+(\d+)',
    re.IGNORECASE,
)


class AssetExtractor:
    """从 PDF 中提取图片和表格，输出完整资产数据。

    使用 PyMuPDF 提取图片/坐标，pdfplumber 提取表格。
    """

    @staticmethod
    def extract_assets_from_pdf(pdf_path: str, paper_id: int) -> List[Dict]:
        """主入口：合并 figure 和 table 提取结果"""
        figures = AssetExtractor._extract_figures(pdf_path, paper_id)
        tables = AssetExtractor._extract_tables(pdf_path, paper_id)
        return figures + tables

    # ------------------------------------------------------------------
    # Figure 提取 (PyMuPDF)
    # ------------------------------------------------------------------
    @staticmethod
    def _extract_figures(pdf_path: str, paper_id: int) -> List[Dict]:
        try:
            import fitz
        except ImportError:
            logger.warning("PyMuPDF (fitz) not installed, skipping figure extraction")
            return []

        os.makedirs(IMAGE_DIR, exist_ok=True)
        assets: List[Dict] = []

        try:
            doc = fitz.open(pdf_path)
        except Exception as e:
            logger.warning("Failed to open PDF for figure extraction: %s", e)
            return []

        for page_idx in range(len(doc)):
            page = doc[page_idx]
            page_num = page_idx + 1
            page_text = page.get_text() or ""
            images = page.get_images(full=True)

            for img_info in images:
                xref = img_info[0]
                try:
                    base_image = doc.extract_image(xref)
                except Exception:
                    continue

                if not base_image or not base_image.get("image"):
                    continue

                width = base_image.get("width", 0)
                height = base_image.get("height", 0)
                if width < MIN_WIDTH or height < MIN_HEIGHT:
                    continue

                img_bytes = base_image["image"]
                ext = base_image.get("ext", "png")
                img_hash = hashlib.md5(img_bytes).hexdigest()[:12]
                filename = f"paper{paper_id}_p{page_num}_{img_hash}.{ext}"
                filepath = os.path.join(IMAGE_DIR, filename)

                if not os.path.exists(filepath):
                    with open(filepath, "wb") as f:
                        f.write(img_bytes)

                # bbox
                bbox_json = None
                try:
                    img_rects = page.get_image_rects(xref)
                    if img_rects:
                        r = img_rects[0]
                        bbox_json = json.dumps({
                            "x0": round(r.x0, 1), "y0": round(r.y0, 1),
                            "x1": round(r.x1, 1), "y1": round(r.y1, 1),
                        })
                except Exception:
                    pass

                # 找最近的 caption
                caption = AssetExtractor._find_nearest_caption(
                    page_text, bbox_json, "figure"
                )

                # 图片周围文本
                raw_text = AssetExtractor._extract_nearby_text(
                    page_text, bbox_json, 500
                )

                assets.append({
                    'asset_type': 'figure',
                    'file_path': filepath,
                    'caption': caption,
                    'page': page_num,
                    'bbox_json': bbox_json,
                    'raw_text': raw_text,
                    'structured_content_json': None,
                    'node_id': None,
                })

        doc.close()

        # 去重：同一页相同 hash 的图片只保留一张
        seen = set()
        deduped = []
        for a in assets:
            key = a['file_path']
            if key not in seen:
                seen.add(key)
                deduped.append(a)
        return deduped

    # ------------------------------------------------------------------
    # Table 提取 (pdfplumber)
    # ------------------------------------------------------------------
    @staticmethod
    def _extract_tables(pdf_path: str, paper_id: int) -> List[Dict]:
        try:
            import pdfplumber
        except ImportError:
            logger.warning("pdfplumber not installed, skipping table extraction")
            return []

        assets: List[Dict] = []

        try:
            pdf = pdfplumber.open(pdf_path)
        except Exception as e:
            logger.warning("Failed to open PDF for table extraction: %s", e)
            return []

        # 记录哪些页已通过 pdfplumber 成功提取到表格
        pages_with_tables: set = set()

        for page_idx, page in enumerate(pdf.pages):
            page_num = page_idx + 1
            page_text = page.extract_text() or ""

            # 策略1: 默认 pdfplumber 表格检测
            tables = page.find_tables()
            good_tables = [t for t in tables if len(t.extract() or []) >= 2]

            for tbl_idx, table_obj in enumerate(good_tables):
                try:
                    rows = table_obj.extract()
                except Exception:
                    continue

                if not rows or len(rows) < 2:
                    continue

                # 清洗行数据：去掉 None，合并换行
                cleaned = AssetExtractor._clean_table_rows(rows)
                if not cleaned or len(cleaned) < 2:
                    continue

                headers = cleaned[0]
                data_rows = cleaned[1:]

                # 构造 structured_content_json
                markdown = AssetExtractor._rows_to_markdown(headers, data_rows)
                structured = json.dumps({
                    "headers": headers,
                    "rows": data_rows,
                    "markdown": markdown,
                }, ensure_ascii=False)

                # bbox 来自 pdfplumber table bbox
                bbox_json = None
                try:
                    bbox = table_obj.bbox  # (x0, top, x1, bottom)
                    if bbox:
                        bbox_json = json.dumps({
                            "x0": round(bbox[0], 1), "y0": round(bbox[1], 1),
                            "x1": round(bbox[2], 1), "y1": round(bbox[3], 1),
                        })
                except Exception:
                    pass

                # caption
                caption = AssetExtractor._find_nearest_caption(
                    page_text, bbox_json, "table"
                )

                assets.append({
                    'asset_type': 'table',
                    'file_path': None,
                    'caption': caption,
                    'page': page_num,
                    'bbox_json': bbox_json,
                    'raw_text': markdown[:500] if markdown else None,
                    'structured_content_json': structured,
                    'node_id': None,
                })
                pages_with_tables.add(page_num)

        # 策略3: 文本回退 — 扫描页面文字中的 "Table N." 模式
        # 对于 pdfplumber 完全失败的页面，从纯文本中提取表格内容
        text_tables = AssetExtractor._extract_tables_from_text(pdf, pages_with_tables)
        assets.extend(text_tables)

        pdf.close()
        return assets

    @staticmethod
    def _extract_tables_from_text(
        pdf, pages_with_tables: set
    ) -> List[Dict]:
        """从页面纯文本中检测 'Table N.' 标记并提取表格内容。

        用于 pdfplumber 无法检测到结构化表格的情况（无边框表格）。
        """
        # 匹配 'Table N.' 表头行及其后续内容
        _TABLE_HEADER_RE = re.compile(
            r'(Table\s*\d+)\s*[.:]\s*(.{5,300})',
            re.IGNORECASE,
        )
        assets: List[Dict] = []
        seen_labels: set = set()  # 避免重复

        for page_idx, page in enumerate(pdf.pages):
            page_num = page_idx + 1
            if page_num in pages_with_tables:
                continue

            page_text = page.extract_text() or ''
            matches = list(_TABLE_HEADER_RE.finditer(page_text))
            if not matches:
                continue

            for m in matches:
                label = re.sub(r'\s+', '', m.group(1))  # 'Table1'
                if label in seen_labels:
                    continue
                seen_labels.add(label)

                caption_full = m.group(0).strip()
                # caption 只取标题句(到第一个换行或数据行起始处)
                caption_end = caption_full.find('\n')
                if caption_end > 0:
                    caption = caption_full[:caption_end].strip()
                else:
                    caption = caption_full[:200].strip()

                # 提取表标题之后的文本块作为 raw_text
                start_pos = m.end()
                # 找到下一个 section 标题或 Figure/Table 标记作为结束
                rest = page_text[start_pos:]
                # 截取合理长度的表数据文本
                raw_text = rest[:1500].strip()

                if len(raw_text) < 20:
                    continue

                assets.append({
                    'asset_type': 'table',
                    'file_path': None,
                    'caption': caption,
                    'page': page_num,
                    'bbox_json': None,
                    'raw_text': raw_text[:800],
                    'structured_content_json': None,
                    'node_id': None,
                })

        return assets

    # ------------------------------------------------------------------
    # Caption 查找
    # ------------------------------------------------------------------
    @staticmethod
    def _find_nearest_caption(
        page_text: str, bbox_json: Optional[str], asset_type: str
    ) -> Optional[str]:
        """从页面文本中查找与 asset_type 匹配的 caption。

        策略：
        1. 找到所有 Figure/Table 标注
        2. 按类型过滤（figure→Figure/Fig., table→Table）
        3. 如有多个同类 caption，取第一个（后续可用 bbox 距离优化）
        """
        if not page_text:
            return None

        matches = _CAPTION_RE.findall(page_text)
        if not matches:
            return None

        type_prefix = "table" if asset_type == "table" else "fig"
        filtered = [
            m.strip() for m in matches
            if m.strip().lower().startswith(type_prefix)
            or (type_prefix == "fig" and m.strip().lower().startswith("figure"))
        ]

        if filtered:
            return filtered[0]
        # 没有严格匹配时回退到第一个
        return matches[0].strip() if matches else None

    # ------------------------------------------------------------------
    # 辅助方法
    # ------------------------------------------------------------------
    @staticmethod
    def _extract_nearby_text(
        page_text: str, bbox_json: Optional[str], max_chars: int
    ) -> Optional[str]:
        """提取图片/表格周围文本"""
        if not page_text:
            return None
        return page_text[:max_chars].strip() or None

    @staticmethod
    def _clean_table_rows(rows: List[List]) -> List[List[str]]:
        """清洗 pdfplumber 表格数据"""
        cleaned = []
        for row in rows:
            if row is None:
                continue
            cells = []
            for cell in row:
                if cell is None:
                    cells.append("")
                else:
                    # 合并单元格内换行
                    cells.append(str(cell).replace("\n", " ").strip())
            # 跳过全空行
            if any(c for c in cells):
                cleaned.append(cells)
        return cleaned

    @staticmethod
    def _rows_to_markdown(headers: List[str], rows: List[List[str]]) -> str:
        """将表格转为 Markdown 格式"""
        if not headers:
            return ""
        header_line = "| " + " | ".join(headers) + " |"
        sep_line = "|" + "|".join("---" for _ in headers) + "|"
        data_lines = []
        for row in rows:
            # 补齐列数
            padded = row + [""] * max(0, len(headers) - len(row))
            data_lines.append("| " + " | ".join(padded[:len(headers)]) + " |")
        return "\n".join([header_line, sep_line] + data_lines)

    @staticmethod
    def extract_assets(text: str) -> List[Dict]:
        """文本模式占位（兼容旧调用）"""
        return []
        return []
