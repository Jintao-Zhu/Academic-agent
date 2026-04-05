import os
import re
import logging
from pathlib import Path
from typing import Dict, Optional

logger = logging.getLogger("structura.pdf_parser")

try:
    import fitz  # PyMuPDF
except ImportError:
    fitz = None

# marker-pdf lazy globals (heavy models, load once)
_marker_converter = None
_marker_ready = False


def _get_marker_converter():
    """Lazy-load marker PdfConverter with GPU model artifacts (singleton)."""
    global _marker_converter, _marker_ready
    if _marker_ready:
        return _marker_converter
    try:
        from marker.converters.pdf import PdfConverter
        from marker.config.parser import ConfigParser
        from marker.models import create_model_dict
        import os
        import torch

        # 减少 CUDA 内存碎片化
        os.environ.setdefault("PYTORCH_CUDA_ALLOC_CONF", "expandable_segments:True")

        # 选择设备：GPU 显存充足时优先 CUDA，否则 CPU
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
            free_mem = torch.cuda.mem_get_info()[0] / 1024 ** 3  # GB
            logger.info("marker-pdf: GPU free memory = %.1f GB", free_mem)
            # 需要至少 3GB 才能加载模型 + 推理激活内存
            device = "cuda" if free_mem >= 3.0 else "cpu"
        else:
            device = "cpu"

        logger.info("marker-pdf: loading models on device=%s", device)
        artifact_dict = create_model_dict(device=device)

        # 对原生文本 PDF，直接跳过 OCR，避免在识别阶段额外占用显存。
        # 这类文档已有可用文本层，marker 主要用于版面和 Markdown 渲染。
        config = ConfigParser({
            "batch_multiplier": 0.25,
            "disable_ocr": True,
            "force_ocr": False,
        })
        _marker_converter = PdfConverter(
            artifact_dict=artifact_dict,
            config=config.generate_config_dict(),
        )
        logger.info("marker-pdf PdfConverter initialized (device=%s)", device)
    except Exception as e:
        logger.exception("Failed to initialize marker-pdf: %s", e)
        _marker_converter = None
        # 不锁定 _marker_ready，允许下次重试
        return None
    _marker_ready = True
    return _marker_converter


def _has_cuda() -> bool:
    try:
        import torch
        return torch.cuda.is_available()
    except ImportError:
        return False


class PDFParser:
    """PDF 解析：优先 marker-pdf（结构化 Markdown），回退 PyMuPDF"""

    @staticmethod
    def is_native_pdf(file_path: str) -> bool:
        try:
            with open(file_path, 'rb') as f:
                head = f.read(8192)
                return b'/Filter /FlateDecode' in head or b'/ObjStm' in head
        except FileNotFoundError:
            return False

    @staticmethod
    def _looks_low_quality(text: str) -> bool:
        sample = (text or "").strip()
        if len(sample) < 120:
            return True
        printable = sum(1 for ch in sample[:2000] if ch.isprintable())
        ratio = printable / max(1, min(len(sample), 2000))
        return ratio < 0.85

    # ------------------------------------------------------------------
    # marker-pdf 转换
    # ------------------------------------------------------------------
    @staticmethod
    def parse_with_marker(file_path: str, paper_id: int) -> Optional[Dict]:
        """
        用 marker-pdf 将 PDF 转成 Markdown + 图片。
        返回 {'markdown': str, 'images': {name: PIL.Image}, 'text': str, 'page_count': int, 'pages': [...]}
        失败返回 None。
        """
        converter = _get_marker_converter()
        if converter is None:
            return None

        try:
            rendered = converter(file_path)
        except Exception as e:
            logger.exception("marker-pdf conversion failed for paper %s: %s", paper_id, e)
            return None

        markdown: str = rendered.markdown
        images: dict = rendered.images  # {filename: PIL.Image}

        # 保存图片到 workspace/papers/{paper_id}/
        img_dir = Path("workspace/papers") / str(paper_id)
        img_dir.mkdir(parents=True, exist_ok=True)
        for img_name, img_obj in images.items():
            img_path = img_dir / img_name
            try:
                img_obj.save(str(img_path))
            except Exception as e:
                logger.warning("Failed to save marker image %s: %s", img_name, e)

        # 将 markdown 内的图片引用替换为 API 地址
        def _rewrite_img(m):
            alt = m.group(1)
            fname = m.group(2)
            return f"![{alt}](/api/static/papers/{paper_id}/{fname})"

        markdown = re.sub(r'!\[([^\]]*)\]\(([^)]+)\)', _rewrite_img, markdown)

        # 提取纯文本（去除 markdown 标记）用于后续分节 / 抽取
        plain_text = re.sub(r'!\[[^\]]*\]\([^)]*\)', '', markdown)
        plain_text = re.sub(r'\[([^\]]*)\]\([^)]*\)', r'\1', plain_text)
        plain_text = re.sub(r'[#*_`~>|]', '', plain_text)

        # 估算页数
        page_count = converter.page_count or 0

        # 构造逐页 pages（marker 不提供逐页文本，用全文作为一个 page）
        pages = [{'page': i + 1, 'text': ''} for i in range(page_count)]
        if pages:
            pages[0]['text'] = plain_text

        return {
            'markdown': markdown,
            'images': images,
            'text': plain_text,
            'page_count': page_count,
            'pages': pages,
        }

    # ------------------------------------------------------------------
    # PyMuPDF 回退
    # ------------------------------------------------------------------
    @staticmethod
    def extract_text(file_path: str) -> Dict:
        if not fitz:
            logger.warning("PyMuPDF (fitz) not installed, returning empty text")
            return {
                'text': '', 'page_count': 0,
                'is_native': False, 'quality_low': True, 'pages': [],
            }

        total_text = ""
        pages = []
        page_count = 0

        try:
            doc = fitz.open(file_path)
            page_count = len(doc)
            for i, page in enumerate(doc, start=1):
                page_text = page.get_text() or ""
                total_text += page_text + "\n"
                pages.append({'page': i, 'text': page_text})
            doc.close()
        except Exception as e:
            logger.warning("Failed to extract text with PyMuPDF: %s", e)
            page_count = 0
            total_text = ""
            pages = []

        return {
            'text': total_text,
            'page_count': page_count,
            'is_native': PDFParser.is_native_pdf(file_path),
            'quality_low': PDFParser._looks_low_quality(total_text),
            'pages': pages,
        }
