# 文件位置：backend/schemas.py
from pydantic import BaseModel, Field
from typing import List, Optional, Generic, TypeVar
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


class RAGSource(BaseModel):
    """RAG 检索溯源条目"""
    paper_id: int = Field(description="论文 ID")
    paper_title: str = Field(description="论文标题")
    node_id: Optional[int] = Field(None, description="章节节点 ID")
    page: Optional[int] = Field(None, description="页码")
    content: str = Field(description="文档块内容")
    score: float = Field(description="相似度得分")
    source_type: str = Field("text", description="来源类型: text/figure/table")
    asset_id: Optional[int] = Field(None, description="关联资源 ID")
    caption: Optional[str] = Field(None, description="图表标题")


class RAGQueryResponse(BaseModel):
    """RAG 检索问答响应"""
    answer: str = Field(description="生成的回答")
    sources: List[RAGSource] = Field(description="溯源列表")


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
