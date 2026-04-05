"""外部论文导入服务：DOI / arXiv / URL。"""
import logging
import os
import re
import xml.etree.ElementTree as ET
from datetime import datetime
from typing import Dict, Optional, Tuple

import httpx
from sqlalchemy.orm import Session

from backend import models

logger = logging.getLogger("structura.import_service")

UPLOAD_DIR = "workspace/uploads"


def _sanitize_filename(name: str) -> str:
    """清理文件名，移除不安全字符"""
    name = re.sub(r'[^\w\s\-.]', '_', name)
    return name[:100]


def _fetch_doi_metadata(doi: str) -> Dict:
    """从 CrossRef API 获取 DOI 元数据。失败时返回降级信息。"""
    logger.info(f"Fetching metadata for DOI: {doi}")
    try:
        with httpx.Client(timeout=20.0, follow_redirects=True) as client:
            resp = client.get(f"https://api.crossref.org/works/{doi}")
            resp.raise_for_status()
            payload = resp.json().get("message", {})
    except Exception as exc:
        logger.warning("CrossRef fetch failed for DOI=%s: %s", doi, exc)
        return {
            "title": f"Paper from DOI: {doi}",
            "authors": "Unknown Authors",
            "year": None,
            "abstract": None,
            "pdf_url": None,
        }

    title = ""
    title_list = payload.get("title") or []
    if title_list:
        title = title_list[0]

    authors = payload.get("author") or []
    author_names = []
    for a in authors:
        given = (a.get("given") or "").strip()
        family = (a.get("family") or "").strip()
        name = " ".join(part for part in [given, family] if part).strip()
        if name:
            author_names.append(name)

    year = None
    issued = payload.get("issued", {}).get("date-parts", [])
    if issued and issued[0]:
        year = issued[0][0]

    abstract = payload.get("abstract")

    pdf_url = None
    for link in payload.get("link", []) or []:
        ctype = (link.get("content-type") or "").lower()
        if "pdf" in ctype:
            pdf_url = link.get("URL")
            break

    return {
        "title": title or f"Paper from DOI: {doi}",
        "authors": ", ".join(author_names) if author_names else "Unknown Authors",
        "year": year,
        "abstract": abstract,
        "pdf_url": pdf_url,
    }


def _fetch_arxiv_metadata(arxiv_id: str) -> Dict:
    """从 arXiv API 获取元数据。失败时返回降级信息。"""
    logger.info(f"Fetching metadata for arXiv: {arxiv_id}")
    clean_id = arxiv_id.replace("arxiv:", "").strip()
    try:
        with httpx.Client(timeout=20.0, follow_redirects=True) as client:
            resp = client.get("http://export.arxiv.org/api/query", params={"id_list": clean_id})
            resp.raise_for_status()
            xml_text = resp.text
    except Exception as exc:
        logger.warning("arXiv API fetch failed for id=%s: %s", clean_id, exc)
        return {
            "title": f"Paper from arXiv: {clean_id}",
            "authors": "Unknown Authors",
            "year": None,
            "abstract": None,
            "pdf_url": f"https://arxiv.org/pdf/{clean_id}.pdf",
        }

    try:
        ns = {
            "atom": "http://www.w3.org/2005/Atom",
            "arxiv": "http://arxiv.org/schemas/atom",
        }
        root = ET.fromstring(xml_text)
        entry = root.find("atom:entry", ns)
        if entry is None:
            raise ValueError("No entry in arXiv response")

        title = (entry.findtext("atom:title", default="", namespaces=ns) or "").strip()
        summary = (entry.findtext("atom:summary", default="", namespaces=ns) or "").strip()
        published = entry.findtext("atom:published", default="", namespaces=ns)
        year = int(published[:4]) if len(published) >= 4 and published[:4].isdigit() else None

        author_nodes = entry.findall("atom:author", ns)
        author_names = []
        for node in author_nodes:
            name = (node.findtext("atom:name", default="", namespaces=ns) or "").strip()
            if name:
                author_names.append(name)

        pdf_url = None
        for link in entry.findall("atom:link", ns):
            title_attr = (link.attrib.get("title") or "").lower()
            type_attr = (link.attrib.get("type") or "").lower()
            href = link.attrib.get("href")
            if href and (title_attr == "pdf" or "pdf" in type_attr):
                pdf_url = href if href.endswith(".pdf") else f"{href}.pdf"
                break

        if not pdf_url:
            pdf_url = f"https://arxiv.org/pdf/{clean_id}.pdf"

        return {
            "title": title or f"Paper from arXiv: {clean_id}",
            "authors": ", ".join(author_names) if author_names else "Unknown Authors",
            "year": year,
            "abstract": summary or None,
            "pdf_url": pdf_url,
        }
    except Exception as exc:
        logger.warning("arXiv parse failed for id=%s: %s", clean_id, exc)
        return {
            "title": f"Paper from arXiv: {clean_id}",
            "authors": "Unknown Authors",
            "year": None,
            "abstract": None,
            "pdf_url": f"https://arxiv.org/pdf/{clean_id}.pdf",
        }


def _download_pdf(url: str, dest_path: str) -> bool:
    """下载 PDF 文件到指定路径并校验 PDF 头。"""
    logger.info(f"Downloading PDF from: {url}")
    try:
        os.makedirs(os.path.dirname(dest_path), exist_ok=True)
        with httpx.Client(timeout=45.0, follow_redirects=True) as client:
            with client.stream("GET", url, headers={"User-Agent": "AcademicAgent/1.0"}) as resp:
                resp.raise_for_status()
                with open(dest_path, "wb") as f:
                    for chunk in resp.iter_bytes(8192):
                        if chunk:
                            f.write(chunk)

        with open(dest_path, "rb") as f:
            head = f.read(5)
        if head != b"%PDF-":
            logger.warning("Downloaded file is not a valid PDF header: %s", url)
            os.remove(dest_path)
            return False
        return True
    except Exception as exc:
        logger.warning("Download failed url=%s error=%s", url, exc)
        if os.path.exists(dest_path):
            os.remove(dest_path)
        return False


def import_paper(db: Session, project_id: int,
                 doi: Optional[str] = None,
                 arxiv_id: Optional[str] = None,
                 url: Optional[str] = None) -> Tuple[models.Paper, Dict]:
    """导入外部论文

    返回: (Paper 对象, 元数据字典)
    """
    if not any([doi, arxiv_id, url]):
        raise ValueError("必须提供 doi、arxiv_id 或 url 中的至少一个")

    metadata = {}
    source_type = "url"
    pdf_url = url

    if doi:
        source_type = "doi"
        metadata = _fetch_doi_metadata(doi)
        pdf_url = metadata.get("pdf_url") or pdf_url
    elif arxiv_id:
        source_type = "arxiv"
        metadata = _fetch_arxiv_metadata(arxiv_id)
        pdf_url = metadata.get("pdf_url") or pdf_url

    title = metadata.get("title") or f"Imported paper ({source_type})"
    authors = metadata.get("authors")
    year = metadata.get("year")
    abstract = metadata.get("abstract")

    # 生成文件名并下载
    timestamp = datetime.now().strftime("%Y%m%d%H%M%S")
    safe_name = _sanitize_filename(title)
    filename = f"{timestamp}_{safe_name}.pdf"
    os.makedirs(UPLOAD_DIR, exist_ok=True)
    file_path = os.path.join(UPLOAD_DIR, filename)

    download_ok = False
    if pdf_url:
        download_ok = _download_pdf(pdf_url, file_path)

    if not download_ok:
        # PDF 下载失败或无 URL，创建空记录让用户手动补充
        file_path = ""
        status = "needs_review"
    else:
        status = "uploaded"

    paper = models.Paper(
        project_id=project_id,
        title=title,
        authors=authors,
        publish_year=year,
        abstract=abstract,
        doi=doi,
        pdf_path=file_path,
        status=status,
        source_type=source_type,
    )
    db.add(paper)
    db.commit()
    db.refresh(paper)

    logger.info(f"Imported paper {paper.id}: {title} (source={source_type}, status={status})")
    return paper, metadata
