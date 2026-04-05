# 文件位置：backend/models.py
import enum

from sqlalchemy import Column, Integer, String, ForeignKey, Text, DateTime, Enum as SQLEnum
from sqlalchemy.orm import relationship, backref
from datetime import datetime
from .database import Base

class ProjectScenario(str, enum.Enum):
    review = "review"
    benchmark = "benchmark"
    gap = "gap"
    general = "general"


class Project(Base):
    """宏观工作区：例如 '强化学习综述项目'"""
    __tablename__ = "projects"
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, index=True)
    scenario = Column(
        SQLEnum(ProjectScenario, name="projectscenario", native_enum=False),
        nullable=False,
        default=ProjectScenario.general,
    )
    created_at = Column(DateTime, default=datetime.utcnow)
    papers = relationship("Paper", back_populates="project", cascade="all, delete-orphan")

class Paper(Base):
    """单篇论文元数据"""
    __tablename__ = "papers"
    id = Column(Integer, primary_key=True, index=True)
    project_id = Column(Integer, ForeignKey("projects.id"))
    title = Column(String, index=True)
    authors = Column(String, nullable=True)
    publish_year = Column(Integer, nullable=True)
    pdf_path = Column(String)  # 指向 workspace/uploads/ 下的文件
    status = Column(String, default="uploaded")

    # 扩展字段
    doi = Column(String, nullable=True)
    abstract = Column(Text, nullable=True)
    source_type = Column(String, nullable=True)  # upload / doi / arxiv / url
    parse_error = Column(Text, nullable=True)
    page_count = Column(Integer, nullable=True)
    language = Column(String, nullable=True)
    markdown_content = Column(Text, nullable=True)  # marker-pdf 转换的 Markdown 全文
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    project = relationship("Project", back_populates="papers")
    nodes = relationship("DocumentNode", back_populates="paper", cascade="all, delete-orphan")


class PaperExtraction(Base):
    """论文四维抽取结果"""
    __tablename__ = "paper_extractions"

    id = Column(Integer, primary_key=True, index=True)
    paper_id = Column(Integer, ForeignKey("papers.id"), nullable=False)

    problem_text = Column(Text, nullable=True)
    problem_page = Column(Integer, nullable=True)
    problem_node_id = Column(Integer, ForeignKey("document_nodes.id"), nullable=True)
    problem_quote = Column(Text, nullable=True)

    method_text = Column(Text, nullable=True)
    method_page = Column(Integer, nullable=True)
    method_node_id = Column(Integer, ForeignKey("document_nodes.id"), nullable=True)
    method_quote = Column(Text, nullable=True)

    datasets_text = Column(Text, nullable=True)
    datasets_page = Column(Integer, nullable=True)
    datasets_node_id = Column(Integer, ForeignKey("document_nodes.id"), nullable=True)
    datasets_quote = Column(Text, nullable=True)

    metrics_text = Column(Text, nullable=True)
    metrics_page = Column(Integer, nullable=True)
    metrics_node_id = Column(Integer, ForeignKey("document_nodes.id"), nullable=True)
    metrics_quote = Column(Text, nullable=True)

    raw_llm_output = Column(Text, nullable=True)
    confidence = Column(String, nullable=True)
    version = Column(String, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    paper = relationship("Paper", backref="extractions")



class ParseTask(Base):
    """异步/同步解析任务状态跟踪"""
    __tablename__ = "parse_tasks"

    id = Column(Integer, primary_key=True, index=True)
    paper_id = Column(Integer, ForeignKey("papers.id"), nullable=False)
    task_type = Column(String, default="parse")  # parse / extract / asset
    status = Column(String, default="queued")  # queued / running / success / failed / needs_review
    error_message = Column(Text, nullable=True)
    started_at = Column(DateTime, nullable=True)
    finished_at = Column(DateTime, nullable=True)

    paper = relationship("Paper", backref="tasks")

class DocumentNode(Base):
    """核心：基于邻接列表的树状节点，完美映射论文的 Abstract, Method 等层级"""
    __tablename__ = "document_nodes"
    id = Column(Integer, primary_key=True, index=True)
    paper_id = Column(Integer, ForeignKey("papers.id"))
    parent_id = Column(Integer, ForeignKey("document_nodes.id"), nullable=True)

    level = Column(Integer, default=0)
    order_index = Column(Integer, default=0)
    title = Column(String, nullable=True)
    content = Column(Text, nullable=True)
    summary_cache = Column(Text, nullable=True)

    paper = relationship("Paper", back_populates="nodes")
    children = relationship("DocumentNode",
                            backref=backref('parent', remote_side=[id]),
                            cascade="all, delete-orphan")
    assets = relationship("Asset", back_populates="node", cascade="all, delete-orphan")

class Asset(Base):
    """证据对象：论文中提取的图、表、公式，兼具附件和证据双重角色"""
    __tablename__ = "assets"
    id = Column(Integer, primary_key=True, index=True)
    paper_id = Column(Integer, ForeignKey("papers.id"), nullable=True)
    node_id = Column(Integer, ForeignKey("document_nodes.id"), nullable=True)
    asset_type = Column(String, default="figure")  # figure / table / formula
    page = Column(Integer, nullable=True)
    caption = Column(Text, nullable=True)
    file_path = Column(String, nullable=True)  # 指向 workspace/images/
    thumb_path = Column(String, nullable=True)
    bbox_json = Column(Text, nullable=True)  # JSON: {"x0","y0","x1","y1"}
    raw_text = Column(Text, nullable=True)  # OCR 或周边文本
    structured_content_json = Column(Text, nullable=True)  # 表格结构化 JSON
    parse_status = Column(String, default="pending")  # pending / success / failed
    parser_version = Column(String, nullable=True)
    # Vision 分析结果
    visual_summary = Column(Text, nullable=True)  # 多模态模型生成的图片描述
    detected_labels_json = Column(Text, nullable=True)  # JSON: ["label1", "label2"]
    figure_role = Column(String, nullable=True)  # architecture/pipeline/qualitative_result/chart/diagram/other
    vision_model = Column(String, nullable=True)  # 使用的 vision 模型名
    # OCR 增强结果
    ocr_text = Column(Text, nullable=True)  # OCR 识别的图内文字
    ocr_engine = Column(String, nullable=True)  # 使用的 OCR 引擎
    created_at = Column(DateTime, default=datetime.utcnow)

    paper = relationship("Paper", backref="assets")
    node = relationship("DocumentNode", back_populates="assets")


class ExtractionEvidence(Base):
    """4D 证据表：每个维度可对应多条证据（正文、图、表）"""
    __tablename__ = "extraction_evidences"
    id = Column(Integer, primary_key=True, index=True)
    paper_extraction_id = Column(Integer, ForeignKey("paper_extractions.id"), nullable=False)
    dimension = Column(String, nullable=False)  # problem / method / datasets / metrics
    evidence_type = Column(String, nullable=False)  # text / figure / table
    page = Column(Integer, nullable=True)
    node_id = Column(Integer, ForeignKey("document_nodes.id"), nullable=True)
    asset_id = Column(Integer, ForeignKey("assets.id"), nullable=True)
    quote = Column(Text, nullable=True)
    caption = Column(Text, nullable=True)
    relevance_score = Column(String, nullable=True)  # "0.0" - "1.0"
    created_at = Column(DateTime, default=datetime.utcnow)

    extraction = relationship("PaperExtraction", backref="evidences")
    node = relationship("DocumentNode")
    asset = relationship("Asset")


class VectorDocument(Base):
    """向量文档块：RAG 检索用"""
    __tablename__ = "vector_documents"
    id = Column(Integer, primary_key=True, index=True)
    paper_id = Column(Integer, ForeignKey("papers.id"), nullable=False)
    node_id = Column(Integer, ForeignKey("document_nodes.id"), nullable=True)
    asset_id = Column(Integer, ForeignKey("assets.id"), nullable=True)
    source_type = Column(String, default="text")  # text / figure / table
    page = Column(Integer, nullable=True)
    chunk_index = Column(Integer, default=0)
    content = Column(Text, nullable=False)
    caption = Column(Text, nullable=True)
    embedding_model = Column(String, default="placeholder")
    embedding_vector = Column(Text, nullable=True)  # JSON 序列化向量或外部引用 ID
    created_at = Column(DateTime, default=datetime.utcnow)

    paper = relationship("Paper", backref="vector_documents")
    node = relationship("DocumentNode")
    asset = relationship("Asset")


class Annotation(Base):
    """论文笔记与标注：支持笔记、高亮、问题、待办等类型"""
    __tablename__ = "annotations"
    id = Column(Integer, primary_key=True, index=True)
    paper_id = Column(Integer, ForeignKey("papers.id"), nullable=False)
    ann_type = Column(String, default="note")  # note / highlight / question / todo
    content = Column(Text, nullable=False)
    selected_text = Column(Text, nullable=True)  # 高亮的原文
    page_number = Column(Integer, nullable=True)
    color = Column(String, nullable=True)  # yellow / green / blue / pink
    is_resolved = Column(Integer, default=0)  # 用于 question/todo
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    paper = relationship("Paper", backref="annotations")


class Reference(Base):
    """论文参考文献条目"""
    __tablename__ = "references"
    id = Column(Integer, primary_key=True, index=True)
    paper_id = Column(Integer, ForeignKey("papers.id"), nullable=False)
    raw_text = Column(Text, nullable=True)
    title = Column(String, nullable=True)
    authors = Column(String, nullable=True)
    year = Column(Integer, nullable=True)
    doi = Column(String, nullable=True)
    matched_paper_id = Column(Integer, ForeignKey("papers.id"), nullable=True)
    order_index = Column(Integer, default=0)
    created_at = Column(DateTime, default=datetime.utcnow)

    paper = relationship("Paper", foreign_keys=[paper_id], backref="references")
    matched_paper = relationship("Paper", foreign_keys=[matched_paper_id])
