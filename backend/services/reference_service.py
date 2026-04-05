"""参考文献解析服务

骨架版：从论文全文中提取 References 段，逐条解析为结构化条目。
当前使用正则规则匹配，后续可替换为 GROBID / LLM 解析。
"""
import logging
import re
from typing import List, Dict, Optional
from sqlalchemy.orm import Session

from backend import models

logger = logging.getLogger("structura.reference")


def _extract_reference_section(full_text: str) -> str:
    """从全文中提取参考文献段落"""
    # 尝试匹配 References / Bibliography / 参考文献
    patterns = [
        r'(?i)\n\s*(references|bibliography|参考文献)\s*\n',
    ]
    for pat in patterns:
        match = re.search(pat, full_text)
        if match:
            return full_text[match.start():]
    return ""


def _parse_reference_entries(ref_text: str) -> List[str]:
    """将参考文献段落拆分为逐条引用"""
    if not ref_text.strip():
        return []
    # 按编号匹配：[1], [2], ... 或 1., 2., ...
    entries = re.split(r'\n\s*\[?\d+\]?[\.\)]\s*', ref_text)
    entries = [e.strip() for e in entries if e.strip() and len(e.strip()) > 10]
    return entries


def _parse_single_reference(raw: str) -> Dict:
    """解析单条参考文献（骨架版 - 简单正则）"""
    result = {"raw_text": raw, "title": None, "authors": None, "year": None, "doi": None}

    # 尝试提取年份
    year_match = re.search(r'\b(19|20)\d{2}\b', raw)
    if year_match:
        result["year"] = int(year_match.group())

    # 尝试提取 DOI
    doi_match = re.search(r'(10\.\d{4,9}/[^\s,]+)', raw)
    if doi_match:
        result["doi"] = doi_match.group(1).rstrip(".")

    # 简单提取标题：引号内的文本 或 第一个句号前
    title_match = re.search(r'["""](.+?)["""]', raw)
    if title_match:
        result["title"] = title_match.group(1)
    else:
        # 取第一个句号前的内容作为标题
        parts = raw.split(".", 1)
        if len(parts) > 1 and len(parts[1].strip()) > 5:
            result["title"] = parts[1].strip().split(".")[0].strip()

    return result


def extract_references(db: Session, paper_id: int) -> List[models.Reference]:
    """从论文中提取参考文献并写入数据库

    返回: 创建的 Reference 列表
    """
    paper = db.query(models.Paper).filter(models.Paper.id == paper_id).first()
    if not paper:
        return []

    # 获取全文（从 DocumentNode 拼接）
    nodes = (
        db.query(models.DocumentNode)
        .filter(models.DocumentNode.paper_id == paper_id)
        .order_by(models.DocumentNode.order_index)
        .all()
    )
    full_text = "\n\n".join(n.content or "" for n in nodes)

    if not full_text.strip():
        return []

    # 提取参考文献段
    ref_section = _extract_reference_section(full_text)
    if not ref_section:
        logger.info(f"Paper {paper_id}: no reference section found")
        return []

    # 逐条解析
    entries = _parse_reference_entries(ref_section)
    logger.info(f"Paper {paper_id}: found {len(entries)} reference entries")

    # 清除旧记录
    db.query(models.Reference).filter(models.Reference.paper_id == paper_id).delete()
    db.flush()

    refs = []
    for idx, raw in enumerate(entries):
        parsed = _parse_single_reference(raw)
        ref = models.Reference(
            paper_id=paper_id,
            raw_text=parsed["raw_text"],
            title=parsed["title"],
            authors=parsed["authors"],
            year=parsed["year"],
            doi=parsed["doi"],
            order_index=idx + 1,
        )
        db.add(ref)
        refs.append(ref)

    # 尝试匹配项目内已有论文
    project_papers = (
        db.query(models.Paper)
        .filter(models.Paper.project_id == paper.project_id)
        .filter(models.Paper.id != paper_id)
        .all()
    )
    _match_references(refs, project_papers)

    db.commit()
    for r in refs:
        db.refresh(r)
    return refs


def _match_references(refs: List[models.Reference],
                      project_papers: List[models.Paper]):
    """尝试将参考文献匹配到项目内已有论文（基于 DOI 或标题）"""
    for ref in refs:
        # DOI 精确匹配
        if ref.doi:
            for p in project_papers:
                if p.doi and p.doi.lower() == ref.doi.lower():
                    ref.matched_paper_id = p.id
                    break
        # 标题模糊匹配
        if not ref.matched_paper_id and ref.title:
            ref_title = ref.title.lower().strip()
            for p in project_papers:
                if p.title and ref_title in p.title.lower():
                    ref.matched_paper_id = p.id
                    break
