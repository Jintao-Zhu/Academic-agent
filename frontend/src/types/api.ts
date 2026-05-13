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
  evidence_pack?: Record<string, unknown> | null;
  graph_statements?: Record<string, unknown>[] | null;
}

export interface KGEntityResponse {
  id: number;
  entity_type: string;
  display_name: string;
  canonical_name: string;
  aliases?: string | null;
  domain?: string | null;
  version?: string | null;
  meta_json?: string | null;
}

export interface KGStatementResponse {
  id: number;
  statement_type: string;
  subject_entity_id?: number | null;
  predicate: string;
  object_entity_id?: number | null;
  value_num?: string | null;
  value_text?: string | null;
  unit?: string | null;
  qualifiers_json?: string | null;
  paper_id: number;
  confidence?: string | null;
  status: string;
  source_extraction_id?: number | null;
  conflict_key?: string | null;
  conflict_note?: string | null;
}

export interface KGEvidenceLinkResponse {
  id: number;
  statement_id: number;
  paper_id: number;
  node_id?: number | null;
  asset_id?: number | null;
  page?: number | null;
  snippet: string;
  support_type: string;
  offset_start?: number | null;
  offset_end?: number | null;
}

export interface KGPaperFactsResponse {
  paper_id: number;
  entities: KGEntityResponse[];
  statements: KGStatementResponse[];
  evidences: KGEvidenceLinkResponse[];
}

export interface KGConflictItem {
  statement_id: number;
  paper_id: number;
  statement_type: string;
  status: string;
  conflict_key?: string | null;
  conflict_note?: string | null;
  subject: string;
  predicate: string;
  object: string;
  value_num?: string | null;
  value_text?: string | null;
  confidence?: string | null;
  evidence_count: number;
}

export interface KGConflictListResponse {
  items: KGConflictItem[];
  total: number;
}

export interface KGBuildResponse {
  paper_id: number;
  extraction_id?: number | null;
  candidates: number;
  trusted: number;
  rejected: number;
  conflicts: number;
}

export interface DomainKBCategoryResponse {
  id: string;
  title: string;
  description: string;
  concept_ids: string[];
}

export interface DomainKBConceptResponse {
  id: string;
  name: string;
  category: string;
  summary: string;
  aliases: string[];
  prerequisites: string[];
  related: string[];
  source_ids: string[];
  key_questions: string[];
}

export interface DomainKBSourceResponse {
  id: string;
  title: string;
  source_type: string;
  year: number | null;
  summary: string;
  why_it_matters: string;
  tags: string[];
}

export interface DomainKBRelationResponse {
  source_id: string;
  predicate: string;
  target_id: string;
  note: string | null;
}

export interface DomainKBOverviewResponse {
  domain_id: string;
  title: string;
  subtitle: string;
  description: string;
  stats: Record<string, number>;
  categories: DomainKBCategoryResponse[];
  concepts: DomainKBConceptResponse[];
  sources: DomainKBSourceResponse[];
  relations: DomainKBRelationResponse[];
  highlight_questions: string[];
}

export interface DomainKBSearchResponse {
  query: string;
  answer: string;
  matched_concepts: DomainKBConceptResponse[];
  matched_sources: DomainKBSourceResponse[];
  matched_relations: DomainKBRelationResponse[];
  suggested_questions: string[];
  stats: Record<string, number>;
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

export interface ReferenceDiscoverRequest {
  max_references?: number;
  match_by_title?: boolean;
  include_low_confidence?: boolean;
}

export interface ReferenceCandidateResponse {
  id: number;
  project_id: number;
  source_paper_id: number;
  parsed_reference_id: number;
  arxiv_id: string | null;
  title: string | null;
  authors: string[];
  summary: string | null;
  published_at: string | null;
  updated_at: string | null;
  year: number | null;
  categories: string[];
  abs_url: string | null;
  pdf_url: string | null;
  doi: string | null;
  license: string | null;
  source: string;
  match_confidence: number;
  match_status: string;
  is_selected_default: boolean;
  import_status: string;
  existing_paper_id: number | null;
  created_at: string | null;
  imported_at: string | null;
}

export interface ReferenceDiscoverResponse {
  job_id: number;
  status: string;
  total_references: number;
  matched_count: number;
  high_confidence_count: number;
  low_confidence_count: number;
  ambiguous_count: number;
  existing_count: number;
  candidates: ReferenceCandidateResponse[];
}

export interface ReferenceImportRequest {
  candidate_ids: number[];
  download_pdf?: boolean;
  run_extraction?: boolean;
  build_kg?: boolean;
  skip_existing?: boolean;
}

export interface ReferenceImportResponse {
  status: string;
  imported_count: number;
  reused_count: number;
  failed_count: number;
  created_paper_ids: number[];
  reused_paper_ids: number[];
  edge_ids: number[];
  queued_task_ids: number[];
  download_pdf: boolean;
  run_extraction: boolean;
  build_kg: boolean;
  kg_built_paper_ids: number[];
  kg_failed_count: number;
  failures: Array<Record<string, unknown>>;
}

export interface PaperReferenceEdgeResponse {
  id: number;
  project_id: number;
  source_paper_id: number;
  target_paper_id: number;
  target_title: string | null;
  target_authors: string | null;
  target_year: number | null;
  arxiv_id: string | null;
  abs_url: string | null;
  pdf_url: string | null;
  confidence: number;
  relation_type: string;
  source: string;
  import_status: string | null;
  created_at: string | null;
}

export interface PaperReferenceEdgeListResponse {
  items: PaperReferenceEdgeResponse[];
  total: number;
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
