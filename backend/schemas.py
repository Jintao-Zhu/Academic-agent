# 文件位置：backend/schemas.py
from pydantic import BaseModel, Field
from typing import List, Optional, Generic, TypeVar, Dict, Any
from datetime import datetime
from enum import Enum

from backend.models import ProjectScenario

T = TypeVar("T")


# ==========================
# 通用响应包装
# ==========================
class PaginatedResponse(BaseModel):
    """分页列表统一响应"""
    items: list = Field(description="数据列表")
    total: int = Field(description="总记录数")


# ==========================
# 状态枚举
# ==========================
class PaperStatus(str, Enum):
    uploaded = "uploaded"
    queued = "queued"
    parsing = "parsing"
    extracting = "extracting"
    ready = "ready"
    needs_review = "needs_review"
    failed = "failed"


class TaskStatus(str, Enum):
    queued = "queued"
    running = "running"
    success = "success"
    failed = "failed"
    needs_review = "needs_review"


class TaskType(str, Enum):
    parse = "parse"
    extract = "extract"
    asset = "asset"
    index = "index"


class SourceType(str, Enum):
    upload = "upload"
    doi = "doi"
    arxiv = "arxiv"
    url = "url"


# ==========================
# Project 相关的 Schema
# ==========================
class ProjectBase(BaseModel):
    name: str = Field(description="项目名称")
    scenario: ProjectScenario = Field(
        default=ProjectScenario.general,
        description="项目的分析场景诉求"
    )

class ProjectCreate(ProjectBase):
    pass


class ProjectUpdate(BaseModel):
    name: str = Field(description="项目名称")

class ProjectResponse(ProjectBase):
    id: int = Field(description="项目 ID")
    created_at: datetime = Field(description="创建时间")

    class Config:
        from_attributes = True

class ProjectListResponse(BaseModel):
    """项目列表响应"""
    items: List[ProjectResponse] = Field(description="项目列表")
    total: int = Field(description="总数")

# ==========================
# Paper 相关的 Schema
# ==========================
class PaperBase(BaseModel):
    title: str = Field(description="论文标题")
    authors: Optional[str] = Field(None, description="作者")
    publish_year: Optional[int] = Field(None, description="发表年份")

class PaperResponse(PaperBase):
    id: int = Field(description="论文 ID")
    project_id: int = Field(description="所属项目 ID")
    pdf_path: str = Field(description="PDF 文件路径")
    status: PaperStatus = Field(description="论文状态: uploaded/queued/parsing/extracting/ready/needs_review/failed")
    doi: Optional[str] = Field(None, description="DOI 标识")
    abstract: Optional[str] = Field(None, description="摘要")
    source_type: Optional[SourceType] = Field(None, description="来源类型: upload/doi/arxiv/url")
    parse_error: Optional[str] = Field(None, description="解析错误信息")
    page_count: Optional[int] = Field(None, description="PDF 页数")
    language: Optional[str] = Field(None, description="语言")
    markdown_content: Optional[str] = Field(None, description="Marker 转换的 Markdown 全文")
    updated_at: Optional[datetime] = Field(None, description="最后更新时间")

    class Config:
        from_attributes = True

class PaperListResponse(BaseModel):
    """论文列表响应"""
    items: List[PaperResponse] = Field(description="论文列表")
    total: int = Field(description="总数")


class DocumentNodeResponse(BaseModel):
    id: int = Field(description="节点 ID")
    paper_id: int = Field(description="所属论文 ID")
    parent_id: Optional[int] = Field(None, description="父节点 ID")
    level: int = Field(description="层级深度")
    order_index: int = Field(description="排序索引")
    title: Optional[str] = Field(None, description="章节标题")
    content: Optional[str] = Field(None, description="章节内容")
    summary_cache: Optional[str] = Field(None, description="摘要缓存")

    class Config:
        from_attributes = True


class AssetResponse(BaseModel):
    id: int = Field(description="资源 ID")
    paper_id: Optional[int] = Field(None, description="所属论文 ID")
    node_id: Optional[int] = Field(None, description="所属节点 ID")
    asset_type: str = Field(description="资源类型: figure/table/formula")
    page: Optional[int] = Field(None, description="所在页码")
    caption: Optional[str] = Field(None, description="图注/标题")
    file_path: Optional[str] = Field(None, description="资源文件路径")
    thumb_path: Optional[str] = Field(None, description="缩略图路径")
    bbox_json: Optional[str] = Field(None, description="PDF 页内位置 JSON")
    raw_text: Optional[str] = Field(None, description="OCR/周边原始文本")
    structured_content_json: Optional[str] = Field(None, description="表格结构化 JSON")
    parse_status: str = Field(default="pending", description="解析状态: pending/success/failed")
    parser_version: Optional[str] = Field(None, description="解析器版本")
    visual_summary: Optional[str] = Field(None, description="Vision 模型生成的图片描述")
    detected_labels_json: Optional[str] = Field(None, description="检测到的标签 JSON 数组")
    figure_role: Optional[str] = Field(None, description="图片角色: architecture/pipeline/qualitative_result/chart/diagram/other")
    vision_model: Optional[str] = Field(None, description="使用的 vision 模型名")
    ocr_text: Optional[str] = Field(None, description="OCR 识别的图内文字")
    ocr_engine: Optional[str] = Field(None, description="使用的 OCR 引擎")
    created_at: Optional[datetime] = Field(None, description="创建时间")

    class Config:
        from_attributes = True


class AssetResultFact(BaseModel):
    method: str = Field(description="识别到的方法/模型")
    dataset: Optional[str] = Field(None, description="识别到的数据集/任务/基准")
    metric: str = Field(description="识别到的指标")
    value: str = Field(description="指标值")
    row_index: int = Field(description="来源表格行号，从 0 开始")
    column_index: Optional[int] = Field(None, description="来源表格列号，从 0 开始")
    confidence: float = Field(description="启发式置信度")
    evidence: str = Field(description="表格行证据串")
    asset_id: int = Field(description="来源资源 ID")
    page: Optional[int] = Field(None, description="来源页码")


class AssetQualityFlag(BaseModel):
    code: str = Field(description="质量标记代码")
    severity: str = Field(description="严重级别: low/medium/high")
    message: str = Field(description="可读说明")


class AssetDeepDiveResponse(BaseModel):
    asset_id: int = Field(description="资源 ID")
    paper_id: Optional[int] = Field(None, description="论文 ID")
    asset_type: str = Field(description="资源类型")
    table: Dict[str, Any] = Field(default_factory=dict, description="规范化表格结构")
    result_facts: List[AssetResultFact] = Field(default_factory=list, description="结果事实候选")
    figure_profile: Dict[str, Any] = Field(default_factory=dict, description="架构图/结果图解析概览")
    quality_flags: List[AssetQualityFlag] = Field(default_factory=list, description="质量标记")


class AssetKGFactBuildResponse(BaseModel):
    asset_id: int = Field(description="资源 ID")
    created_statements: int = Field(description="创建或复用的 KG statement 数量")
    statement_ids: List[int] = Field(default_factory=list, description="KG statement ID 列表")
    result_facts: List[AssetResultFact] = Field(default_factory=list, description="入图谱的候选事实")


class ExtractionEvidenceResponse(BaseModel):
    """4D 证据条目"""
    id: int
    paper_extraction_id: int
    dimension: str = Field(description="维度: problem/method/datasets/metrics")
    evidence_type: str = Field(description="证据类型: text/figure/table")
    page: Optional[int] = None
    node_id: Optional[int] = None
    asset_id: Optional[int] = None
    quote: Optional[str] = None
    caption: Optional[str] = None
    relevance_score: Optional[str] = None
    created_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class FieldWithProvenance(BaseModel):
    """带溯源信息的抽取字段（向后兼容）"""
    text: Optional[str] = Field(None, description="抽取文本 / summary")
    page: Optional[int] = Field(None, description="所在页码")
    node_id: Optional[int] = Field(None, description="所属章节节点 ID")
    quote: Optional[str] = Field(None, description="原文引用片段")


class EvidenceItem(BaseModel):
    """单条证据"""
    type: str = Field(description="证据类型: text/figure/table")
    page: Optional[int] = Field(None, description="页码")
    node_id: Optional[int] = Field(None, description="章节节点 ID")
    asset_id: Optional[int] = Field(None, description="关联 asset ID")
    quote: Optional[str] = Field(None, description="原文引用")
    caption: Optional[str] = Field(None, description="图表标题")
    relevance_score: Optional[str] = Field(None, description="相关性分数")


class DimensionWithEvidence(BaseModel):
    """维度抽取结果 + 多条证据"""
    summary: Optional[str] = Field(None, description="该维度的文字摘要")
    evidence: List[EvidenceItem] = Field(default_factory=list, description="支撑证据列表")
    # 向后兼容字段
    text: Optional[str] = Field(None, description="（兼容旧版）抽取文本")
    page: Optional[int] = Field(None, description="（兼容旧版）首条证据页码")
    node_id: Optional[int] = Field(None, description="（兼容旧版）首条证据节点 ID")
    quote: Optional[str] = Field(None, description="（兼容旧版）首条证据引用")


class PaperExtractionResponse(BaseModel):
    id: int = Field(description="抽取记录 ID")
    paper_id: int = Field(description="所属论文 ID")
    problem: DimensionWithEvidence = Field(description="研究问题")
    method: DimensionWithEvidence = Field(description="方法")
    datasets: DimensionWithEvidence = Field(description="数据集")
    metrics: DimensionWithEvidence = Field(description="评价指标")
    raw_llm_output: Optional[str] = Field(None, description="LLM 原始输出")
    confidence: Optional[str] = Field(None, description="置信度")
    version: Optional[str] = Field(None, description="抽取版本")
    created_at: datetime = Field(description="创建时间")

    class Config:
        from_attributes = True


class MatrixCellEvidence(BaseModel):
    """矩阵单元格内的一条证据"""
    type: str = Field(description="证据类型: text/figure/table")
    page: Optional[int] = Field(None)
    asset_id: Optional[int] = Field(None)
    quote: Optional[str] = Field(None)
    caption: Optional[str] = Field(None)


class MatrixCell(BaseModel):
    """矩阵单元格：文本摘要 + 关联证据"""
    text: Optional[str] = Field(None, description="摘要文本")
    evidence: List[MatrixCellEvidence] = Field(default_factory=list, description="关联证据")


class MatrixRow(BaseModel):
    """矩阵单行：一篇论文的四维值"""
    paper_id: int = Field(description="论文 ID")
    title: str = Field(description="论文标题")
    problem: MatrixCell = Field(default_factory=MatrixCell)
    method: MatrixCell = Field(default_factory=MatrixCell)
    datasets: MatrixCell = Field(default_factory=MatrixCell)
    metrics: MatrixCell = Field(default_factory=MatrixCell)


class MatrixPaperRef(BaseModel):
    """矩阵中引用的论文摘要"""
    id: int = Field(description="论文 ID")
    title: str = Field(description="论文标题")


class MatrixResponse(BaseModel):
    """对比矩阵响应"""
    papers: List[MatrixPaperRef] = Field(description="参与矩阵的论文列表")
    dimensions: List[str] = Field(description="维度列表: problem/method/datasets/metrics")
    rows: List[MatrixRow] = Field(description="矩阵数据行")


class GapAnalysisRequest(BaseModel):
    """Gap 分析请求"""
    paper_ids: Optional[List[int]] = Field(None, description="指定论文 ID 列表，为空则使用项目全部论文")
    dimensions: Optional[List[str]] = Field(None, description="指定维度列表，为空则使用全部四维")
    topic: Optional[str] = Field(None, description="研究主题关键词（可选）")


class GapAnalysisEvidence(BaseModel):
    """Gap 分析证据条目"""
    paper_id: int = Field(description="论文 ID")
    title: str = Field(description="论文标题")
    dimension: str = Field(description="维度名称")
    value: Optional[str] = Field(None, description="该维度的抽取值")
    evidence_type: str = Field("text", description="证据类型: text/figure/table")
    asset_id: Optional[int] = Field(None, description="关联资源 ID")
    caption: Optional[str] = Field(None, description="图表标题")


class GapAnalysisResponse(BaseModel):
    """Gap 分析响应"""
    covered_directions: List[str] = Field(description="已覆盖的方向")
    missing_directions: List[str] = Field(description="缺失的方向")
    potential_gaps: List[str] = Field(description="潜在研究空白")
    evidence: List[GapAnalysisEvidence] = Field(description="证据列表")
    llm_summary: Optional[str] = Field(None, description="LLM 生成的总体分析摘要")


class ReportGenerateRequest(BaseModel):
    """项目报告生成请求"""
    report_type: str = Field(
        default="literature_review",
        description="报告类型: literature_review/technical_report/gap_report",
    )
    language: str = Field(default="zh", description="输出语言: zh/en")
    topic: Optional[str] = Field(None, description="报告主题或聚焦问题")
    paper_ids: Optional[List[int]] = Field(None, description="限定纳入报告的论文 ID")
    include_gap: bool = Field(default=True, description="是否包含 Gap 分析章节")
    include_kg: bool = Field(default=True, description="是否包含 KG 结构化事实章节")
    include_references: bool = Field(default=True, description="是否包含参考文献/引用清单")
    citation_style: str = Field(default="numeric", description="引用样式: numeric/author_year")


class ReportSection(BaseModel):
    id: str
    title: str
    content: str


class ReportSourceRef(BaseModel):
    paper_id: int
    citation_key: str
    title: str
    authors: Optional[str] = None
    year: Optional[int] = None
    doi: Optional[str] = None
    source_type: Optional[str] = None


class ReportGenerateResponse(BaseModel):
    project_id: int
    title: str
    report_type: str
    language: str
    format: str = "markdown"
    markdown: str
    outline: List[ReportSection]
    sources: List[ReportSourceRef]
    stats: Dict[str, Any]
    generated_at: datetime


class ParseTaskResponse(BaseModel):
    id: int = Field(description="任务 ID")
    paper_id: int = Field(description="论文 ID")
    task_type: TaskType = Field(description="任务类型: parse/extract/asset")
    status: TaskStatus = Field(description="任务状态: queued/running/success/failed/needs_review")
    error_message: Optional[str] = Field(None, description="错误信息")
    started_at: Optional[datetime] = Field(None, description="开始时间")
    finished_at: Optional[datetime] = Field(None, description="结束时间")

    class Config:
        from_attributes = True


# ==========================
# RAG 相关 Schema
# ==========================
class IndexPaperRequest(BaseModel):
    """构建索引请求（可选参数预留）"""
    pass


class IndexPaperResponse(BaseModel):
    """构建索引响应"""
    paper_id: int = Field(description="论文 ID")
    chunks_created: int = Field(description="生成的文档块数量")
    message: str = Field(description="结果说明")


class RAGQueryRequest(BaseModel):
    """RAG 检索问答请求"""
    question: str = Field(description="用户问题")
    top_k: int = Field(5, ge=1, le=50, description="返回的最相关文档块数量")
    paper_ids: Optional[List[int]] = Field(None, description="限定检索的论文 ID 列表，必须属于当前项目")
    source_types: Optional[List[str]] = Field(None, description="限定证据类型: text/figure/table")
    min_score: Optional[float] = Field(None, ge=-1.0, le=1.0, description="覆盖默认最低检索分数")
    retrieval_mode: Optional[str] = Field("hybrid", description="检索模式: hybrid/vector")
    session_id: Optional[str] = Field(None, description="会话 ID，用于上下文记忆管理")
    current_task_type: Optional[str] = Field(None, description="任务类型: summary/compare/gap_analysis/qa/graph_build/report")
    output_mode: Optional[str] = Field(None, description="输出模式: table/paragraph/report/graph")
    language: Optional[str] = Field(None, description="输出语言，如 zh/en")
    constraints: Optional[Dict[str, Any]] = Field(None, description="用户约束条件")


class RAGSource(BaseModel):
    """RAG 检索溯源条目"""
    paper_id: int = Field(description="论文 ID")
    paper_title: str = Field(description="论文标题")
    node_id: Optional[int] = Field(None, description="章节节点 ID")
    page: Optional[int] = Field(None, description="页码")
    content: str = Field(description="文档块内容")
    score: float = Field(description="相似度得分")
    vector_score: Optional[float] = Field(None, description="向量相似度得分")
    lexical_score: Optional[float] = Field(None, description="关键词覆盖得分")
    source_type: str = Field("text", description="来源类型: text/figure/table")
    asset_id: Optional[int] = Field(None, description="关联资源 ID")
    caption: Optional[str] = Field(None, description="图表标题")


class RAGQueryResponse(BaseModel):
    """RAG 检索问答响应"""
    answer: str = Field(description="生成的回答")
    sources: List[RAGSource] = Field(description="溯源列表")
    evidence_pack: Optional[dict] = Field(None, description="图谱+检索融合的证据包")
    graph_statements: Optional[List[dict]] = Field(None, description="命中的图谱声明（内部追溯结构）")
    retrieval_stats: Optional[dict] = Field(None, description="检索与自动索引统计")
    context_pack: Optional[dict] = Field(None, description="上下文构建结果（调试可见）")


class SessionStateResponse(BaseModel):
    id: int
    session_id: str
    project_id: int
    current_task_type: str
    active_paper_ids: List[int] = Field(default_factory=list)
    active_entities: Dict[str, Any] = Field(default_factory=dict)
    output_mode: Optional[str] = None
    language: Optional[str] = None
    constraints: Dict[str, Any] = Field(default_factory=dict)
    latest_user_goal: Optional[str] = None
    updated_at: Optional[datetime] = None


class ConversationTurnResponse(BaseModel):
    id: int
    session_id: str
    role: str
    content: str
    turn_index: int
    importance_score: Optional[str] = None
    is_archived: int
    created_at: datetime

    class Config:
        from_attributes = True


class ConversationSummaryResponse(BaseModel):
    id: int
    session_id: str
    project_id: int
    summary_type: str
    source_turn_start: Optional[int] = None
    source_turn_end: Optional[int] = None
    summary_text: str
    structured_delta_json: Optional[str] = None
    importance_score: Optional[str] = None
    is_archived: int
    created_at: datetime


class MemoryItemResponse(BaseModel):
    id: int
    project_id: int
    session_id: Optional[str] = None
    memory_type: str
    title: str
    summary_text: str
    structured_data_json: Optional[str] = None
    source_summary_id: Optional[int] = None
    source_turn_ids: Optional[str] = None
    importance_score: Optional[str] = None
    confidence: Optional[str] = None
    is_pinned: int
    is_deleted: int
    created_at: datetime
    updated_at: datetime


class ContextBuildRequest(BaseModel):
    session_id: str
    project_id: int
    query: str
    top_k_memories: int = Field(5, ge=1, le=20)
    top_k_evidence: int = Field(5, ge=1, le=20)


class CompactRequest(BaseModel):
    project_id: int


class KGEntityResponse(BaseModel):
    id: int
    entity_type: str
    display_name: str
    canonical_name: str
    aliases: Optional[str] = None
    domain: Optional[str] = None
    version: Optional[str] = None
    meta_json: Optional[str] = None

    class Config:
        from_attributes = True


class KGStatementResponse(BaseModel):
    id: int
    statement_type: str
    subject_entity_id: Optional[int] = None
    predicate: str
    object_entity_id: Optional[int] = None
    value_num: Optional[str] = None
    value_text: Optional[str] = None
    unit: Optional[str] = None
    qualifiers_json: Optional[str] = None
    paper_id: int
    confidence: Optional[str] = None
    status: str
    source_extraction_id: Optional[int] = None
    conflict_key: Optional[str] = None
    conflict_note: Optional[str] = None

    class Config:
        from_attributes = True


class KGEvidenceLinkResponse(BaseModel):
    id: int
    statement_id: int
    paper_id: int
    node_id: Optional[int] = None
    asset_id: Optional[int] = None
    page: Optional[int] = None
    snippet: str
    support_type: str
    offset_start: Optional[int] = None
    offset_end: Optional[int] = None

    class Config:
        from_attributes = True


class KGBuildResponse(BaseModel):
    paper_id: int
    extraction_id: Optional[int] = None
    candidates: int
    trusted: int
    rejected: int
    conflicts: int


class KGRebuildProjectResponse(BaseModel):
    project_id: int
    papers_processed: int
    total_candidates: int
    total_trusted: int
    total_rejected: int
    total_conflicts: int


class KGPaperFactsResponse(BaseModel):
    paper_id: int
    entities: List[KGEntityResponse]
    statements: List[KGStatementResponse]
    evidences: List[KGEvidenceLinkResponse]


class KGProjectGraphNode(BaseModel):
    id: int
    entity_type: str
    label: str
    canonical_name: str
    paper_count: int = 0
    statement_count: int = 0


class KGProjectGraphEdge(BaseModel):
    id: int
    source_id: int
    target_id: int
    predicate: str
    statement_type: str
    status: str
    paper_id: int
    value_text: Optional[str] = None
    value_num: Optional[str] = None
    confidence: Optional[str] = None
    evidence_count: int = 0


class KGProjectResultItem(BaseModel):
    statement_id: int
    paper_id: int
    paper_title: str
    method: str
    dataset: str
    metric: str
    value_num: Optional[str] = None
    value_text: Optional[str] = None
    unit: Optional[str] = None
    confidence: Optional[str] = None
    status: str


class KGProjectGraphResponse(BaseModel):
    project_id: int
    nodes: List[KGProjectGraphNode]
    edges: List[KGProjectGraphEdge]
    results: List[KGProjectResultItem]
    stats: Dict[str, Any]


class KGMethodResultItem(BaseModel):
    paper_id: int
    method: str
    dataset: str
    metric: str
    value_num: Optional[str] = None
    value_text: Optional[str] = None
    unit: Optional[str] = None
    status: str
    confidence: Optional[str] = None
    statement_id: int
    evaluation_entity_id: Optional[int] = None


class KGMethodResultsResponse(BaseModel):
    method: str
    dataset: Optional[str] = None
    metric: Optional[str] = None
    items: List[KGMethodResultItem]


class KGConflictItem(BaseModel):
    statement_id: int
    paper_id: int
    statement_type: str
    status: str
    conflict_key: Optional[str] = None
    conflict_note: Optional[str] = None
    subject: str
    predicate: str
    object: str
    value_num: Optional[str] = None
    value_text: Optional[str] = None
    confidence: Optional[str] = None
    evidence_count: int


class KGConflictListResponse(BaseModel):
    items: List[KGConflictItem]
    total: int


class DomainKBCategoryResponse(BaseModel):
    id: str
    title: str
    description: str
    concept_ids: List[str]


class DomainKBConceptResponse(BaseModel):
    id: str
    name: str
    category: str
    summary: str
    aliases: List[str]
    prerequisites: List[str]
    related: List[str]
    source_ids: List[str]
    key_questions: List[str]


class DomainKBSourceResponse(BaseModel):
    id: str
    title: str
    source_type: str
    year: Optional[int] = None
    summary: str
    why_it_matters: str
    tags: List[str]


class DomainKBRelationResponse(BaseModel):
    source_id: str
    predicate: str
    target_id: str
    note: Optional[str] = None


class DomainKBOverviewResponse(BaseModel):
    domain_id: str
    title: str
    subtitle: str
    description: str
    stats: Dict[str, int]
    categories: List[DomainKBCategoryResponse]
    concepts: List[DomainKBConceptResponse]
    sources: List[DomainKBSourceResponse]
    relations: List[DomainKBRelationResponse]
    highlight_questions: List[str]


class DomainKBSearchResponse(BaseModel):
    query: str
    answer: str
    matched_concepts: List[DomainKBConceptResponse]
    matched_sources: List[DomainKBSourceResponse]
    matched_relations: List[DomainKBRelationResponse]
    suggested_questions: List[str]
    stats: Dict[str, int]


class DomainKBConceptUpsertRequest(BaseModel):
    id: Optional[str] = Field(None, description="概念 ID；为空时由名称生成")
    name: str = Field(description="概念名称")
    category: str = Field(default="custom", description="所属分类 ID")
    summary: str = Field(default="", description="概念定义/说明")
    aliases: List[str] = Field(default_factory=list)
    prerequisites: List[str] = Field(default_factory=list)
    related: List[str] = Field(default_factory=list)
    source_ids: List[str] = Field(default_factory=list)
    key_questions: List[str] = Field(default_factory=list)


class DomainKBMutationResponse(BaseModel):
    success: bool
    message: str
    overview: DomainKBOverviewResponse


class DomainKBSuggestionResponse(BaseModel):
    entity_id: int
    entity_type: str
    name: str
    canonical_name: str
    suggested_category: str
    aliases: List[str] = Field(default_factory=list)
    summary: str
    evidence_count: int = 0
    already_in_kb: bool = False


class DomainKBSuggestionListResponse(BaseModel):
    items: List[DomainKBSuggestionResponse]
    total: int


# ==========================
# 外部导入 Schema
# ==========================
class PaperImportRequest(BaseModel):
    """外部论文导入请求"""
    project_id: int = Field(description="目标项目 ID")
    doi: Optional[str] = Field(None, description="DOI 标识")
    arxiv_id: Optional[str] = Field(None, description="arXiv ID，如 2301.07041")
    url: Optional[str] = Field(None, description="PDF 直链 URL")


class PaperImportResponse(BaseModel):
    """外部论文导入响应"""
    paper_id: int = Field(description="创建的论文 ID")
    title: str = Field(description="论文标题")
    source_type: str = Field(description="来源类型: doi/arxiv/url")
    status: str = Field(description="当前状态")
    message: str = Field(description="结果说明")
    metadata: Optional[dict] = Field(None, description="获取到的元数据")


# ==========================
# 参考文献 Schema
# ==========================
class ReferenceResponse(BaseModel):
    """参考文献条目"""
    id: int = Field(description="参考文献 ID")
    paper_id: int = Field(description="所属论文 ID")
    raw_text: Optional[str] = Field(None, description="原始引用文本")
    title: Optional[str] = Field(None, description="标题")
    authors: Optional[str] = Field(None, description="作者")
    year: Optional[int] = Field(None, description="发表年份")
    doi: Optional[str] = Field(None, description="DOI")
    matched_paper_id: Optional[int] = Field(None, description="匹配到的项目内论文 ID")
    order_index: int = Field(description="引用序号")

    class Config:
        from_attributes = True


class ReferenceListResponse(BaseModel):
    """参考文献列表响应"""
    items: List[ReferenceResponse] = Field(description="参考文献列表")
    total: int = Field(description="总数")


class ReferenceDiscoverRequest(BaseModel):
    """参考文献扩展发现请求"""
    max_references: int = Field(default=50, ge=1, le=100, description="最多处理参考文献数，硬上限 100")
    match_by_title: bool = Field(default=True, description="没有 arXiv ID 时是否用标题检索 arXiv 候选")
    include_low_confidence: bool = Field(default=True, description="是否保留低置信和歧义候选供用户确认")


class ReferenceCitingDiscoverRequest(BaseModel):
    """向后引用发现请求"""
    max_results: int = Field(default=20, ge=1, le=50, description="最多发现多少篇引用当前论文的候选")
    include_existing: bool = Field(default=True, description="是否返回项目内已经存在的候选")


class ReferenceCandidateResponse(BaseModel):
    id: int
    project_id: int
    source_paper_id: int
    parsed_reference_id: int
    arxiv_id: Optional[str] = None
    title: Optional[str] = None
    authors: List[str] = Field(default_factory=list)
    summary: Optional[str] = None
    published_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    year: Optional[int] = None
    categories: List[str] = Field(default_factory=list)
    abs_url: Optional[str] = None
    pdf_url: Optional[str] = None
    doi: Optional[str] = None
    license: Optional[str] = None
    source: str = "arxiv"
    match_confidence: float = 0.0
    match_status: str
    is_selected_default: bool = False
    import_status: str
    existing_paper_id: Optional[int] = None
    created_at: Optional[datetime] = None
    imported_at: Optional[datetime] = None


class ReferenceDiscoverResponse(BaseModel):
    job_id: int
    status: str
    total_references: int
    matched_count: int
    high_confidence_count: int
    low_confidence_count: int
    ambiguous_count: int
    existing_count: int
    candidates: List[ReferenceCandidateResponse]


class ReferenceImportRequest(BaseModel):
    candidate_ids: List[int] = Field(description="用户确认导入的候选 ID")
    download_pdf: bool = Field(default=False, description="是否下载 PDF，默认关闭")
    run_extraction: bool = Field(default=False, description="下载 PDF 后是否进入解析/抽取队列")
    build_kg: bool = Field(default=False, description="是否在抽取完成后构建 KG；会自动启用 PDF 下载和解析")
    skip_existing: bool = Field(default=True, description="项目内已有论文时是否复用")


class ReferenceImportResponse(BaseModel):
    status: str
    imported_count: int
    reused_count: int
    failed_count: int
    created_paper_ids: List[int]
    reused_paper_ids: List[int]
    edge_ids: List[int]
    queued_task_ids: List[int]
    download_pdf: bool
    run_extraction: bool
    build_kg: bool
    kg_built_paper_ids: List[int] = Field(default_factory=list)
    kg_failed_count: int = 0
    failures: List[dict] = Field(default_factory=list)


class PaperReferenceEdgeResponse(BaseModel):
    id: int
    project_id: int
    source_paper_id: int
    target_paper_id: int
    target_title: Optional[str] = None
    target_authors: Optional[str] = None
    target_year: Optional[int] = None
    arxiv_id: Optional[str] = None
    abs_url: Optional[str] = None
    pdf_url: Optional[str] = None
    confidence: float = 0.0
    relation_type: str = "cites"
    source: str = "reference_import"
    import_status: Optional[str] = None
    created_at: Optional[datetime] = None


class PaperReferenceEdgeListResponse(BaseModel):
    items: List[PaperReferenceEdgeResponse]
    total: int


class ReferenceGraphNode(BaseModel):
    id: str
    node_type: str = Field(description="paper/candidate")
    paper_id: Optional[int] = None
    candidate_id: Optional[int] = None
    title: str
    authors: Optional[str] = None
    year: Optional[int] = None
    doi: Optional[str] = None
    arxiv_id: Optional[str] = None
    source: Optional[str] = None
    status: Optional[str] = None
    pool_layer: str = Field(description="seed/cited/citing/cited_candidate/citing_candidate")
    import_status: Optional[str] = None
    match_status: Optional[str] = None
    confidence: float = 0.0
    abs_url: Optional[str] = None
    pdf_url: Optional[str] = None


class ReferenceGraphEdge(BaseModel):
    id: str
    edge_type: str = Field(description="paper_edge/candidate_edge")
    source_id: str
    target_id: str
    relation_type: str = "cites"
    source_paper_id: Optional[int] = None
    target_paper_id: Optional[int] = None
    candidate_id: Optional[int] = None
    confidence: float = 0.0
    source: str = "reference_import"
    import_status: Optional[str] = None


class ReferenceGraphResponse(BaseModel):
    project_id: int
    nodes: List[ReferenceGraphNode]
    edges: List[ReferenceGraphEdge]
    stats: Dict[str, Any]


# ==========================
# LLM 设置 Schema
# ==========================
class LLMSettingsRequest(BaseModel):
    """保存 LLM 配置请求"""
    provider: str = Field(description="模型提供商: mock / qwen / openai / custom")
    api_key: str = Field(default="", description="API Key，留空表示不修改")
    base_url: str = Field(default="", description="自定义 Base URL")
    model: str = Field(default="qwen-plus", description="模型名称")
    vision_model: str = Field(default="", description="Vision 模型名称（如 qwen-vl-plus），留空不启用")
    timeout: int = Field(default=30, ge=5, le=300, description="超时秒数")


class LLMSettingsResponse(BaseModel):
    """LLM 配置响应（API Key 脱敏）"""
    provider: str
    api_key_masked: str = Field(description="API Key 脱敏显示")
    base_url: str
    model: str
    vision_model: str = Field(default="", description="Vision 模型名称")
    timeout: int
    is_configured: bool = Field(description="是否已配置真实密钥")


class LLMTestResponse(BaseModel):
    """连接测试响应"""
    success: bool
    provider: str
    message: str


# ==========================
# 笔记与标注 Schema
# ==========================
class AnnotationType(str, Enum):
    note = "note"
    highlight = "highlight"
    question = "question"
    todo = "todo"


class AnnotationCreate(BaseModel):
    ann_type: AnnotationType = Field(default=AnnotationType.note, description="标注类型")
    content: str = Field(description="标注内容")
    selected_text: Optional[str] = Field(None, description="高亮的原文片段")
    page_number: Optional[int] = Field(None, description="关联页码")
    color: Optional[str] = Field(None, description="高亮颜色: yellow/green/blue/pink")


class AnnotationUpdate(BaseModel):
    content: Optional[str] = Field(None, description="更新内容")
    color: Optional[str] = Field(None, description="更新颜色")
    is_resolved: Optional[int] = Field(None, description="标记为已解决 (0/1)")


class AnnotationResponse(BaseModel):
    id: int
    paper_id: int
    ann_type: str
    content: str
    selected_text: Optional[str]
    page_number: Optional[int]
    color: Optional[str]
    is_resolved: int
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


# ==========================
# 翻译 Schema
# ==========================
class TranslateRequest(BaseModel):
    text: str = Field(description="要翻译的文本")
    target_lang: str = Field(default="zh", description="目标语言: zh/en/ja/ko/de/fr 等")
    source_lang: Optional[str] = Field(None, description="源语言，为空则自动检测")


class TranslateResponse(BaseModel):
    original: str
    translated: str
    source_lang: str
    target_lang: str


# ==========================
# Vision 分析 Schema
# ==========================
class VisionAnalysisResult(BaseModel):
    """单个 Asset 的 Vision 分析结果"""
    asset_id: int = Field(description="资源 ID")
    visual_summary: str = Field(description="图片内容描述")
    detected_labels: List[str] = Field(default_factory=list, description="检测到的标签")
    figure_role: str = Field(description="图片角色: architecture/pipeline/qualitative_result/chart/diagram/other")


class VisionAnalysisResponse(BaseModel):
    """Vision 批量分析响应"""
    paper_id: int = Field(description="论文 ID")
    analyzed: int = Field(description="分析的 figure 数量")
    results: List[VisionAnalysisResult] = Field(description="分析结果列表")
    message: str = Field(description="结果说明")
