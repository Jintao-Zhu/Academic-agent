/**
 * StructuraScholar API Types
 *
 * 自动生成自 API 契约 v0.1.0
 * 🔒 已冻结 - 与后端接口保持同步
 */

// ============================================================================
// 枚举类型
// ============================================================================

export enum PaperStatus {
  Uploaded = 'uploaded',
  Queued = 'queued',
  Parsing = 'parsing',
  Extracting = 'extracting',
  Ready = 'ready',
  NeedsReview = 'needs_review',
  Failed = 'failed',
}

export enum SourceType {
  Upload = 'upload',
  DOI = 'doi',
  ArXiv = 'arxiv',
  URL = 'url',
}

export enum TaskType {
  Parse = 'parse',
  Extract = 'extract',
  Asset = 'asset',
}

export enum TaskStatus {
  Queued = 'queued',
  Running = 'running',
  Success = 'success',
  Failed = 'failed',
  NeedsReview = 'needs_review',
}

export enum ProjectScenario {
  Review = 'review',
  Benchmark = 'benchmark',
  Gap = 'gap',
  General = 'general',
}

// ============================================================================
// 核心响应类型
// ============================================================================

export interface ProjectResponse {
  id: number;
  name: string;
  scenario: ProjectScenario;
  created_at: string; // ISO 8601 datetime
}

export interface PaperResponse {
  id: number;
  project_id: number;
  title: string;
  authors: string | null;
  publish_year: number | null;
  pdf_path: string;
  status: PaperStatus;
  doi: string | null;
  abstract: string | null;
  source_type: SourceType | null;
  parse_error: string | null;
  page_count: number | null;
  language: string | null;
  markdown_content: string | null;
  updated_at: string | null; // ISO 8601 datetime
}

export interface ParseTaskResponse {
  id: number;
  paper_id: number;
  task_type: TaskType;
  status: TaskStatus;
  error_message: string | null;
  started_at: string | null; // ISO 8601 datetime
  finished_at: string | null; // ISO 8601 datetime
}

export interface FieldWithProvenance {
  text: string | null;
  page: number | null;
  node_id: number | null;
  quote: string | null;
}

export interface EvidenceItem {
  type: 'text' | 'figure' | 'table';
  page: number | null;
  node_id: number | null;
  asset_id: number | null;
  quote: string | null;
  caption: string | null;
  relevance_score: number | null;
}

export interface DimensionWithEvidence {
  summary: string | null;
  evidence: EvidenceItem[];
  // 向后兼容
  text: string | null;
  page: number | null;
  node_id: number | null;
  quote: string | null;
}

export interface PaperExtractionResponse {
  id: number;
  paper_id: number;
  problem: DimensionWithEvidence;
  method: DimensionWithEvidence;
  datasets: DimensionWithEvidence;
  metrics: DimensionWithEvidence;
  raw_llm_output: string | null;
  confidence: string | null;
  version: string | null;
  created_at: string; // ISO 8601 datetime
}

export interface MatrixPaperRef {
  paper_id: number;
  title: string;
}

export interface MatrixCellEvidence {
  type: 'text' | 'figure' | 'table';
  page: number | null;
  asset_id: number | null;
  quote: string | null;
  caption: string | null;
}

export interface MatrixCell {
  text: string | null;
  evidence: MatrixCellEvidence[];
}

export interface MatrixRow {
  paper_id: number;
  title: string;
  problem: MatrixCell;
  method: MatrixCell;
  datasets: MatrixCell;
  metrics: MatrixCell;
}

export interface MatrixResponse {
  papers: MatrixPaperRef[];
  dimensions: string[];
  rows: MatrixRow[];
}

export interface GapAnalysisEvidence {
  paper_id: number;
  title: string;
  dimension: string;
  value: string;
  evidence_type: 'text' | 'figure' | 'table';
  asset_id: number | null;
  caption: string | null;
}

export interface GapAnalysisResponse {
  covered_directions: string[];
  missing_directions: string[];
  potential_gaps: string[];
  evidence: GapAnalysisEvidence[];
  llm_summary: string | null;
}

export interface RAGSource {
  paper_id: number;
  paper_title: string;
  node_id: number | null;
  page: number | null;
  content: string;
  score: number;
  source_type: 'text' | 'figure' | 'table';
  asset_id: number | null;
  caption: string | null;
}

export interface RAGQueryResponse {
  answer: string;
  sources: RAGSource[];
}

// ============================================================================
// 列表响应类型
// ============================================================================

export interface ProjectListResponse {
  items: ProjectResponse[];
  total: number;
}

export interface PaperListResponse {
  items: PaperResponse[];
  total: number;
}

// ============================================================================
// 请求类型
// ============================================================================

export interface ProjectCreate {
  name: string;
  scenario?: ProjectScenario;
}

export type ProjectCreateRequest = ProjectCreate;

export interface ProjectUpdate {
  name: string;
}

export type ProjectUpdateRequest = ProjectUpdate;

export interface PaperImportRequest {
  project_id: number;
  doi?: string;
  arxiv_id?: string;
  url?: string;
}

export interface PaperImportResponse {
  paper_id: number;
  title: string;
  source_type: string;
  status: string;
  message: string;
  metadata?: Record<string, unknown> | null;
}

export interface GapAnalysisRequest {
  paper_ids?: number[];
  dimensions?: string[];
  topic?: string;
}

export interface RAGQueryRequest {
  question: string;
  top_k?: number;
}

// ============================================================================
// 辅助类型
// ============================================================================

export interface DocumentNodeResponse {
  id: number;
  paper_id: number;
  parent_id: number | null;
  level: number;
  order_index: number;
  title: string | null;
  content: string | null;
  summary_cache: string | null;
}

export interface AssetResponse {
  id: number;
  paper_id: number | null;
  node_id: number | null;
  asset_type: string; // "figure" | "table" | "formula"
  page: number | null;
  caption: string | null;
  file_path: string | null;
  thumb_path: string | null;
  bbox_json: string | null;
  raw_text: string | null;
  structured_content_json: string | null;
  parse_status: string;
  parser_version: string | null;
  visual_summary: string | null;
  detected_labels_json: string | null;
  figure_role: string | null;
  vision_model: string | null;
  ocr_text: string | null;
  ocr_engine: string | null;
  created_at: string | null;
}

export interface ExtractionEvidenceResponse {
  id: number;
  paper_extraction_id: number;
  dimension: string; // "problem" | "method" | "datasets" | "metrics"
  evidence_type: string; // "text" | "figure" | "table"
  page: number | null;
  node_id: number | null;
  asset_id: number | null;
  quote: string | null;
  caption: string | null;
  relevance_score: string | null;
  created_at: string | null;
}

export interface ReferenceResponse {
  id: number;
  paper_id: number;
  raw_text: string | null;
  title: string | null;
  authors: string | null;
  year: number | null;
  doi: string | null;
  matched_paper_id: number | null;
  order_index: number;
  created_at: string; // ISO 8601 datetime
}

// ============================================================================
// LLM 设置类型
// ============================================================================

export type LLMProvider = 'mock' | 'qwen' | 'openai' | 'custom'

export interface LLMSettingsRequest {
  provider: LLMProvider
  api_key: string
  base_url: string
  model: string
  vision_model: string
  timeout: number
}

export interface LLMSettingsResponse {
  provider: string
  api_key_masked: string
  base_url: string
  model: string
  vision_model: string
  timeout: number
  is_configured: boolean
}

export interface LLMTestResponse {
  success: boolean
  provider: string
  message: string
}

// ============================================================================
// API 客户端辅助类型
// ============================================================================

export interface APIError {
  detail: string;
}

export interface ValidationError {
  loc: (string | number)[];
  msg: string;
  type: string;
}

export interface HTTPValidationError {
  detail: ValidationError[];
}

// ============================================================================
// 笔记与标注类型
// ============================================================================

export type AnnotationType = 'note' | 'highlight' | 'question' | 'todo'

export interface AnnotationCreate {
  ann_type: AnnotationType
  content: string
  selected_text?: string
  page_number?: number
  color?: string
}

export interface AnnotationUpdate {
  content?: string
  color?: string
  is_resolved?: number
}

export interface AnnotationResponse {
  id: number
  paper_id: number
  ann_type: AnnotationType
  content: string
  selected_text: string | null
  page_number: number | null
  color: string | null
  is_resolved: number
  created_at: string
  updated_at: string
}

// ============================================================================
// 翻译类型
// ============================================================================

export interface TranslateRequest {
  text: string
  target_lang: string
  source_lang?: string
}

export interface TranslateResponse {
  original: string
  translated: string
  source_lang: string
  target_lang: string
}

// ============================================================================
// Vision 分析类型
// ============================================================================

export type FigureRole = 'architecture' | 'pipeline' | 'qualitative_result' | 'chart' | 'diagram' | 'other'

export interface VisionAnalysisResult {
  asset_id: number
  visual_summary: string
  detected_labels: string[]
  figure_role: FigureRole
}

export interface VisionAnalysisResponse {
  paper_id: number
  analyzed: number
  results: VisionAnalysisResult[]
  message: string
}
