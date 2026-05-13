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


class SessionTaskType(str, enum.Enum):
    summary = "summary"
    compare = "compare"
    gap_analysis = "gap_analysis"
    qa = "qa"
    graph_build = "graph_build"
    report = "report"


class SummaryType(str, enum.Enum):
    window_summary = "window_summary"
    phase_summary = "phase_summary"
    checkpoint = "checkpoint"


class MemoryType(str, enum.Enum):
    task_checkpoint = "task_checkpoint"
    preference = "preference"
    conclusion = "conclusion"
    filter_constraint = "filter_constraint"
    note = "note"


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
    metadata_json = Column(Text, nullable=True)  # JSON 扩展元数据：arxiv_id/abs_url/pdf_url/categories/license/source 等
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


class ParsedReference(Base):
    """从某篇 source paper 中解析出的原始参考文献条目。"""
    __tablename__ = "parsed_references"

    id = Column(Integer, primary_key=True, index=True)
    project_id = Column(Integer, ForeignKey("projects.id"), nullable=False, index=True)
    source_paper_id = Column(Integer, ForeignKey("papers.id"), nullable=False, index=True)
    raw_text = Column(Text, nullable=False)
    title = Column(String, nullable=True)
    authors_json = Column(Text, nullable=True)
    year = Column(Integer, nullable=True)
    doi = Column(String, nullable=True)
    arxiv_id = Column(String, nullable=True, index=True)
    parse_status = Column(String, default="partial")  # parsed / partial / failed
    created_at = Column(DateTime, default=datetime.utcnow)

    project = relationship("Project")
    source_paper = relationship("Paper", foreign_keys=[source_paper_id], backref="parsed_references")


class ReferenceCandidate(Base):
    """参考文献经 arXiv 等外部来源匹配后的导入候选。"""
    __tablename__ = "reference_candidates"

    id = Column(Integer, primary_key=True, index=True)
    project_id = Column(Integer, ForeignKey("projects.id"), nullable=False, index=True)
    source_paper_id = Column(Integer, ForeignKey("papers.id"), nullable=False, index=True)
    parsed_reference_id = Column(Integer, ForeignKey("parsed_references.id"), nullable=False, index=True)
    arxiv_id = Column(String, nullable=True, index=True)
    title = Column(String, nullable=True)
    authors_json = Column(Text, nullable=True)
    summary = Column(Text, nullable=True)
    published_at = Column(DateTime, nullable=True)
    updated_at = Column(DateTime, nullable=True)
    categories_json = Column(Text, nullable=True)
    abs_url = Column(String, nullable=True)
    pdf_url = Column(String, nullable=True)
    doi = Column(String, nullable=True)
    license = Column(String, nullable=True)
    source = Column(String, default="arxiv")
    match_confidence = Column(String, nullable=True)
    match_status = Column(String, default="unmatched")  # high_confidence / low_confidence / ambiguous / unmatched
    is_selected_default = Column(Integer, default=0)
    import_status = Column(String, default="pending")  # pending / imported / skipped / failed / existing
    created_at = Column(DateTime, default=datetime.utcnow)
    imported_at = Column(DateTime, nullable=True)

    project = relationship("Project")
    source_paper = relationship("Paper", foreign_keys=[source_paper_id], backref="reference_candidates")
    parsed_reference = relationship("ParsedReference", backref="candidates")


class ReferenceImportJob(Base):
    """一次参考文献发现或导入任务的汇总记录。"""
    __tablename__ = "reference_import_jobs"

    id = Column(Integer, primary_key=True, index=True)
    project_id = Column(Integer, ForeignKey("projects.id"), nullable=False, index=True)
    source_paper_id = Column(Integer, ForeignKey("papers.id"), nullable=False, index=True)
    status = Column(String, default="pending")  # pending / running / completed / failed
    total_references = Column(Integer, default=0)
    matched_count = Column(Integer, default=0)
    imported_count = Column(Integer, default=0)
    failed_count = Column(Integer, default=0)
    options_json = Column(Text, nullable=True)
    error_message = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    project = relationship("Project")
    source_paper = relationship("Paper", foreign_keys=[source_paper_id], backref="reference_import_jobs")


class PaperReferenceEdge(Base):
    """项目内论文引用边：source paper cites target paper。"""
    __tablename__ = "paper_reference_edges"

    id = Column(Integer, primary_key=True, index=True)
    project_id = Column(Integer, ForeignKey("projects.id"), nullable=False, index=True)
    source_paper_id = Column(Integer, ForeignKey("papers.id"), nullable=False, index=True)
    target_paper_id = Column(Integer, ForeignKey("papers.id"), nullable=False, index=True)
    parsed_reference_id = Column(Integer, ForeignKey("parsed_references.id"), nullable=True)
    reference_candidate_id = Column(Integer, ForeignKey("reference_candidates.id"), nullable=True)
    relation_type = Column(String, default="cites")
    confidence = Column(String, nullable=True)
    source = Column(String, default="reference_import")
    created_at = Column(DateTime, default=datetime.utcnow)

    project = relationship("Project")
    source_paper = relationship("Paper", foreign_keys=[source_paper_id], backref="outgoing_reference_edges")
    target_paper = relationship("Paper", foreign_keys=[target_paper_id], backref="incoming_reference_edges")
    parsed_reference = relationship("ParsedReference")
    reference_candidate = relationship("ReferenceCandidate")


class KGEntity(Base):
    """知识图谱实体：方法、数据集、指标等规范化实体。"""
    __tablename__ = "kg_entities"
    id = Column(Integer, primary_key=True, index=True)
    entity_type = Column(String, nullable=False, index=True)  # Paper/Method/Dataset/Metric/Task/Evaluation/Claim/Limitation
    display_name = Column(String, nullable=False)
    canonical_name = Column(String, nullable=False, index=True)
    aliases = Column(Text, nullable=True)  # JSON list
    domain = Column(String, nullable=True)
    version = Column(String, nullable=True)
    meta_json = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class KGStatement(Base):
    """知识图谱事实声明：statement-based graph 的核心层。"""
    __tablename__ = "kg_statements"
    id = Column(Integer, primary_key=True, index=True)
    statement_type = Column(String, nullable=False, index=True)  # relation/result/claim/limitation
    subject_entity_id = Column(Integer, ForeignKey("kg_entities.id"), nullable=True)
    predicate = Column(String, nullable=False, index=True)
    object_entity_id = Column(Integer, ForeignKey("kg_entities.id"), nullable=True)
    value_num = Column(String, nullable=True)  # 统一存可序列化数值文本，避免 SQLite 浮点比较差异
    value_text = Column(Text, nullable=True)
    unit = Column(String, nullable=True)
    qualifiers_json = Column(Text, nullable=True)  # JSON: split/setting/higher_is_better/mean_std 等
    paper_id = Column(Integer, ForeignKey("papers.id"), nullable=False, index=True)
    confidence = Column(String, nullable=True)
    status = Column(String, default="candidate", index=True)  # candidate/trusted/rejected
    source_extraction_id = Column(Integer, ForeignKey("paper_extractions.id"), nullable=True)
    conflict_key = Column(String, nullable=True, index=True)
    conflict_note = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    paper = relationship("Paper", backref="kg_statements")
    source_extraction = relationship("PaperExtraction", backref="kg_statements")
    subject_entity = relationship("KGEntity", foreign_keys=[subject_entity_id])
    object_entity = relationship("KGEntity", foreign_keys=[object_entity_id])


class KGEvidenceLink(Base):
    """事实声明与原文证据之间的可追溯链接。"""
    __tablename__ = "kg_evidence_links"
    id = Column(Integer, primary_key=True, index=True)
    statement_id = Column(Integer, ForeignKey("kg_statements.id"), nullable=False, index=True)
    paper_id = Column(Integer, ForeignKey("papers.id"), nullable=False, index=True)
    node_id = Column(Integer, ForeignKey("document_nodes.id"), nullable=True)
    asset_id = Column(Integer, ForeignKey("assets.id"), nullable=True)
    page = Column(Integer, nullable=True)
    snippet = Column(Text, nullable=False)
    support_type = Column(String, nullable=False, default="text")  # text/table/figure/ocr/caption
    offset_start = Column(Integer, nullable=True)
    offset_end = Column(Integer, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    statement = relationship("KGStatement", backref="evidence_links")
    paper = relationship("Paper")
    node = relationship("DocumentNode")
    asset = relationship("Asset")


class KGCanonicalDictionary(Base):
    """实体别名归一字典。"""
    __tablename__ = "kg_canonical_dictionary"
    id = Column(Integer, primary_key=True, index=True)
    entity_type = Column(String, nullable=False, index=True)
    canonical_name = Column(String, nullable=False, index=True)
    alias = Column(String, nullable=False, index=True)
    version = Column(String, nullable=True)
    is_builtin = Column(Integer, default=1)  # 1=true, 0=false
    meta_json = Column(Text, nullable=True)


class SessionState(Base):
    """会话级任务状态快照。"""
    __tablename__ = "session_states"

    id = Column(Integer, primary_key=True, index=True)
    session_id = Column(String, nullable=False, index=True)
    project_id = Column(Integer, ForeignKey("projects.id"), nullable=False, index=True)
    current_task_type = Column(
        SQLEnum(SessionTaskType, name="sessiontasktype", native_enum=False),
        nullable=False,
        default=SessionTaskType.qa,
    )
    active_paper_ids = Column(Text, nullable=True)  # JSON list[int]
    active_entities = Column(Text, nullable=True)  # JSON: method/dataset/metric/task
    output_mode = Column(String, nullable=True)  # table/paragraph/report/graph
    language = Column(String, nullable=True)
    constraints_json = Column(Text, nullable=True)
    latest_user_goal = Column(Text, nullable=True)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    project = relationship("Project")


class ConversationTurn(Base):
    """原始对话轮次，主要服务短期工作记忆。"""
    __tablename__ = "conversation_turns"

    id = Column(Integer, primary_key=True, index=True)
    session_id = Column(String, nullable=False, index=True)
    role = Column(String, nullable=False)
    content = Column(Text, nullable=False)
    turn_index = Column(Integer, nullable=False, index=True)
    importance_score = Column(String, nullable=True)
    is_archived = Column(Integer, default=0, index=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class ConversationSummary(Base):
    """窗口摘要/阶段摘要/检查点。"""
    __tablename__ = "conversation_summaries"

    id = Column(Integer, primary_key=True, index=True)
    session_id = Column(String, nullable=False, index=True)
    project_id = Column(Integer, ForeignKey("projects.id"), nullable=False, index=True)
    summary_type = Column(
        SQLEnum(SummaryType, name="summarytype", native_enum=False),
        nullable=False,
        default=SummaryType.window_summary,
    )
    source_turn_start = Column(Integer, nullable=True)
    source_turn_end = Column(Integer, nullable=True)
    summary_text = Column(Text, nullable=False)
    structured_delta_json = Column(Text, nullable=True)
    importance_score = Column(String, nullable=True)
    is_archived = Column(Integer, default=0, index=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    project = relationship("Project")


class MemoryItem(Base):
    """长期可检索记忆。"""
    __tablename__ = "memory_items"

    id = Column(Integer, primary_key=True, index=True)
    project_id = Column(Integer, ForeignKey("projects.id"), nullable=False, index=True)
    session_id = Column(String, nullable=True, index=True)
    memory_type = Column(
        SQLEnum(MemoryType, name="memorytype", native_enum=False),
        nullable=False,
        default=MemoryType.note,
    )
    title = Column(String, nullable=False)
    summary_text = Column(Text, nullable=False)
    structured_data_json = Column(Text, nullable=True)
    source_summary_id = Column(Integer, ForeignKey("conversation_summaries.id"), nullable=True)
    source_turn_ids = Column(Text, nullable=True)  # JSON list[int]
    importance_score = Column(String, nullable=True)
    confidence = Column(String, nullable=True)
    is_pinned = Column(Integer, default=0, index=True)
    is_deleted = Column(Integer, default=0, index=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    project = relationship("Project")
    source_summary = relationship("ConversationSummary")
