import logging
import os
from typing import Dict, List


logger = logging.getLogger("structura.ocr_service")


class OCRService:
    """布局感知 OCR 服务。

    PDF OCR 优先级：
    1. Unstructured hi_res（如果环境已安装）
    2. PyMuPDF blocks（布局顺序重排，轻量兜底）
    3. 空结果

    图片 OCR 优先级：
    1. EasyOCR（多语言，GPU 可选）
    2. pytesseract（需要系统安装 Tesseract）
    3. PyMuPDF 打开图片提取文字（仅限嵌入文本的 PDF 图片）
    4. 空结果
    """

    # ------------------------------------------------------------------
    # PDF OCR（已有方法保持不变）
    # ------------------------------------------------------------------

    @staticmethod
    def _ocr_with_unstructured(file_path: str) -> Dict:
        try:
            from unstructured.partition.pdf import partition_pdf  # type: ignore
        except Exception:
            return {"ok": False}

        try:
            elements = partition_pdf(
                filename=file_path,
                strategy="hi_res",
                infer_table_structure=True,
                include_page_breaks=True,
            )
            pages: Dict[int, List[str]] = {}
            for el in elements:
                text = (getattr(el, "text", None) or "").strip()
                if not text:
                    continue
                page_num = getattr(getattr(el, "metadata", None), "page_number", None) or 1
                pages.setdefault(int(page_num), []).append(text)

            ordered_pages = []
            merged = []
            for p in sorted(pages.keys()):
                page_text = "\n".join(pages[p]).strip()
                ordered_pages.append({"page": p, "text": page_text})
                if page_text:
                    merged.append(page_text)

            return {
                "ok": True,
                "text": "\n\n".join(merged),
                "page_count": len(ordered_pages),
                "is_native": False,
                "engine": "unstructured_hi_res",
                "pages": ordered_pages,
            }
        except Exception as exc:
            logger.warning("Unstructured OCR failed: %s", exc)
            return {"ok": False}

    @staticmethod
    def _ocr_with_pymupdf_layout(file_path: str) -> Dict:
        try:
            import fitz  # type: ignore
        except Exception:
            return {"ok": False}

        try:
            doc = fitz.open(file_path)
            pages = []
            merged = []
            for i, page in enumerate(doc, start=1):
                blocks = page.get_text("blocks") or []
                # 按 y 再 x 排序，减少双栏错序
                blocks = sorted(blocks, key=lambda b: (round(float(b[1]), 1), round(float(b[0]), 1)))
                lines = []
                for b in blocks:
                    txt = (b[4] or "").strip()
                    if txt:
                        lines.append(txt)
                page_text = "\n".join(lines).strip()
                pages.append({"page": i, "text": page_text})
                if page_text:
                    merged.append(page_text)

            doc.close()
            return {
                "ok": True,
                "text": "\n\n".join(merged),
                "page_count": len(pages),
                "is_native": False,
                "engine": "pymupdf_layout",
                "pages": pages,
            }
        except Exception as exc:
            logger.warning("PyMuPDF layout OCR failed: %s", exc)
            return {"ok": False}

    # ------------------------------------------------------------------
    # 图片文件 OCR（新增：用于分析 figure 中的文字）
    # ------------------------------------------------------------------

    @staticmethod
    def _ocr_image_with_easyocr(file_path: str) -> Dict:
        """使用 EasyOCR 识别图片中的文字（支持中英文）"""
        try:
            import easyocr  # type: ignore
        except ImportError:
            return {"ok": False}

        try:
            reader = easyocr.Reader(["en", "ch_sim"], gpu=False, verbose=False)
            results = reader.readtext(file_path)
            texts = [r[1] for r in results if r[1].strip()]
            return {
                "ok": True,
                "text": "\n".join(texts),
                "engine": "easyocr",
                "detail": [
                    {"text": r[1], "confidence": float(r[2]),
                     "bbox": [[int(p[0]), int(p[1])] for p in r[0]]}
                    for r in results if r[1].strip()
                ],
            }
        except Exception as exc:
            logger.warning("EasyOCR failed for %s: %s", file_path, exc)
            return {"ok": False}

    @staticmethod
    def _ocr_image_with_tesseract(file_path: str) -> Dict:
        """使用 pytesseract 识别图片中的文字"""
        try:
            import pytesseract  # type: ignore
            from PIL import Image  # type: ignore
        except ImportError:
            return {"ok": False}

        try:
            img = Image.open(file_path)
            text = pytesseract.image_to_string(img, lang="eng+chi_sim")
            text = text.strip()
            if not text:
                return {"ok": False}
            return {
                "ok": True,
                "text": text,
                "engine": "tesseract",
            }
        except Exception as exc:
            logger.warning("Tesseract OCR failed for %s: %s", file_path, exc)
            return {"ok": False}

    # ------------------------------------------------------------------
    # 扫描表格 OCR → 结构化
    # ------------------------------------------------------------------

    @staticmethod
    def ocr_table_from_image(file_path: str) -> Dict:
        """尝试从图片中识别表格并结构化

        Returns:
            {
                "ok": bool,
                "headers": [...],
                "rows": [[...], ...],
                "markdown": str,
                "engine": str,
            }
        """
        # 策略1: 用 img2table（如果可用）
        try:
            from img2table.document import Image as Img2TableImage  # type: ignore
            from img2table.ocr import TesseractOCR  # type: ignore

            ocr = TesseractOCR(lang="eng+chi_sim")
            doc = Img2TableImage(src=file_path)
            tables = doc.extract_tables(ocr=ocr)
            if tables:
                tbl = tables[0]  # 取第一个表
                df = tbl.df
                headers = [str(c) for c in df.columns.tolist()]
                rows = [[str(cell) for cell in row] for row in df.values.tolist()]
                md = OCRService._rows_to_markdown(headers, rows)
                return {
                    "ok": True,
                    "headers": headers,
                    "rows": rows,
                    "markdown": md,
                    "engine": "img2table",
                }
        except ImportError:
            pass
        except Exception as exc:
            logger.warning("img2table failed for %s: %s", file_path, exc)

        # 策略2: 纯 OCR → 按空白分列（粗略）
        ocr_result = OCRService.ocr_image(file_path)
        text = ocr_result.get("text", "").strip()
        if not text:
            return {"ok": False}

        lines = [l.strip() for l in text.split("\n") if l.strip()]
        if len(lines) < 2:
            return {"ok": False}

        # 简单启发式：按2个以上连续空格分列
        import re
        rows = []
        for line in lines:
            cells = re.split(r'\s{2,}', line)
            rows.append(cells)

        if not rows:
            return {"ok": False}

        # 取第一行为 header
        max_cols = max(len(r) for r in rows)
        headers = rows[0] + [""] * max(0, max_cols - len(rows[0]))
        data_rows = [r + [""] * max(0, max_cols - len(r)) for r in rows[1:]]

        md = OCRService._rows_to_markdown(headers, data_rows)
        return {
            "ok": True,
            "headers": headers,
            "rows": data_rows,
            "markdown": md,
            "engine": "ocr_heuristic",
        }

    @staticmethod
    def _rows_to_markdown(headers: List[str], rows: List[List[str]]) -> str:
        if not headers:
            return ""
        header_line = "| " + " | ".join(headers) + " |"
        sep_line = "|" + "|".join("---" for _ in headers) + "|"
        data_lines = []
        for row in rows:
            padded = row + [""] * max(0, len(headers) - len(row))
            data_lines.append("| " + " | ".join(padded[:len(headers)]) + " |")
        return "\n".join([header_line, sep_line] + data_lines)

    # ------------------------------------------------------------------
    # 扫描 PDF 检测
    # ------------------------------------------------------------------

    @staticmethod
    def is_scanned_pdf(file_path: str) -> bool:
        """检测 PDF 是否为扫描件（文字极少或全为图片）"""
        try:
            import fitz  # type: ignore
        except ImportError:
            return False

        try:
            doc = fitz.open(file_path)
            total_text_len = 0
            total_pages = len(doc)
            for page in doc:
                text = page.get_text().strip()
                total_text_len += len(text)
            doc.close()

            if total_pages == 0:
                return False
            avg_chars = total_text_len / total_pages
            # 如果每页平均少于 50 个字符，判定为扫描件
            return avg_chars < 50
        except Exception:
            return False

    @staticmethod
    def ocr_scanned_pdf(file_path: str) -> Dict:
        """对扫描 PDF 进行 OCR

        先将每页渲染为图片，再用 OCR 引擎识别。
        """
        try:
            import fitz  # type: ignore
        except ImportError:
            return {"ok": False, "text": "", "engine": "none", "pages": []}

        try:
            doc = fitz.open(file_path)
            pages = []
            merged = []

            for i, page in enumerate(doc, start=1):
                # 渲染为图片
                mat = fitz.Matrix(2, 2)  # 2x 缩放提高 OCR 精度
                pix = page.get_pixmap(matrix=mat)
                img_bytes = pix.tobytes("png")

                # 写临时文件
                import tempfile
                with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as tmp:
                    tmp.write(img_bytes)
                    tmp_path = tmp.name

                try:
                    # OCR 这张图片
                    ocr_result = OCRService.ocr_image(tmp_path)
                    page_text = ocr_result.get("text", "").strip()
                finally:
                    os.unlink(tmp_path)

                pages.append({"page": i, "text": page_text})
                if page_text:
                    merged.append(page_text)

            doc.close()

            return {
                "ok": bool(merged),
                "text": "\n\n".join(merged),
                "page_count": len(pages),
                "is_native": False,
                "engine": "scanned_pdf_ocr",
                "pages": pages,
            }
        except Exception as exc:
            logger.error("Scanned PDF OCR failed: %s", exc)
            return {"ok": False, "text": "", "engine": "none", "pages": []}

    # ------------------------------------------------------------------
    # 统一入口
    # ------------------------------------------------------------------

    @classmethod
    def ocr_image(cls, file_path: str) -> Dict:
        """统一 OCR 入口：支持 PDF 和图片文件"""
        if not file_path or not os.path.exists(file_path):
            return {"text": "", "engine": "none", "pages": []}

        ext = os.path.splitext(file_path)[1].lower()

        # 图片文件 → 图片 OCR
        if ext in (".png", ".jpg", ".jpeg", ".bmp", ".gif", ".webp", ".tiff", ".tif"):
            # 优先 EasyOCR
            result = cls._ocr_image_with_easyocr(file_path)
            if result.get("ok"):
                return result

            # 再用 tesseract
            result = cls._ocr_image_with_tesseract(file_path)
            if result.get("ok"):
                return result

            return {"text": "", "engine": "none", "pages": []}

        # PDF 文件 → PDF OCR
        # 先用版面分析能力更强的 hi_res
        result = cls._ocr_with_unstructured(file_path)
        if result.get("ok"):
            return result

        # 再用轻量布局重排兜底
        result = cls._ocr_with_pymupdf_layout(file_path)
        if result.get("ok"):
            return result

        return {
            "text": "",
            "page_count": 0,
            "is_native": False,
            "engine": "none",
            "pages": [],
        }
