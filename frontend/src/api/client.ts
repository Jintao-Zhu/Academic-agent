/**
 * StructuraScholar API Client
 *
 * 基于 API 契约 v0.1.0 的类型安全客户端
 */

import type {
  ProjectResponse,
  ProjectListResponse,
  ProjectCreate,
  ProjectUpdate,
  PaperResponse,
  PaperListResponse,
  PaperImportRequest,
  PaperImportResponse,
  PaperExtractionResponse,
  ParseTaskResponse,
  MatrixResponse,
  GapAnalysisRequest,
  GapAnalysisResponse,
  RAGQueryRequest,
  RAGQueryResponse,
  DocumentNodeResponse,
  AssetResponse,
  ReferenceResponse,
  LLMSettingsRequest,
  LLMSettingsResponse,
  LLMTestResponse,
  AnnotationCreate,
  AnnotationUpdate,
  AnnotationResponse,
  TranslateRequest,
  TranslateResponse,
  ExtractionEvidenceResponse,
  VisionAnalysisResponse,
  VisionAnalysisResult,
} from '../types/api';

const BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000';

class APIClient {
  private baseURL: string;

  constructor(baseURL: string = BASE_URL) {
    this.baseURL = baseURL;
  }

  private async request<T>(
    endpoint: string,
    options?: RequestInit
  ): Promise<T> {
    const url = `${this.baseURL}${endpoint}`;
    const response = await fetch(url, {
      ...options,
      headers: {
        'Content-Type': 'application/json',
        ...options?.headers,
      },
    });

    if (!response.ok) {
      const error = await response.json().catch(() => ({
        detail: response.statusText,
      }));
      throw new Error(error.detail || 'API request failed');
    }

    if (response.status === 204) {
      return undefined as T;
    }

    const text = await response.text();
    if (!text) {
      return undefined as T;
    }

    return JSON.parse(text) as T;
  }

  // ========================================================================
  // 项目管理
  // ========================================================================

  async createProject(data: ProjectCreate): Promise<ProjectResponse> {
    return this.request('/api/projects/', {
      method: 'POST',
      body: JSON.stringify(data),
    });
  }

  async getProjects(skip = 0, limit = 100): Promise<ProjectListResponse> {
    return this.request(`/api/projects/?skip=${skip}&limit=${limit}`);
  }

  async getProject(id: number): Promise<ProjectResponse> {
    return this.request(`/api/projects/${id}`);
  }

  async updateProject(id: number, data: ProjectUpdate): Promise<ProjectResponse> {
    return this.request(`/api/projects/${id}`, {
      method: 'PATCH',
      body: JSON.stringify(data),
    });
  }

  async deleteProject(id: number): Promise<{ success: boolean; message: string }> {
    return this.request(`/api/projects/${id}`, { method: 'DELETE' });
  }

  // ========================================================================
  // 论文管理
  // ========================================================================

  async uploadPaper(
    projectId: number,
    file: File,
    title?: string
  ): Promise<PaperResponse> {
    const formData = new FormData();
    formData.append('project_id', projectId.toString());
    formData.append('file', file);
    if (title) formData.append('title', title);

    const response = await fetch(`${this.baseURL}/api/papers/upload`, {
      method: 'POST',
      body: formData,
    });

    if (!response.ok) {
      throw new Error('Upload failed');
    }

    return response.json();
  }

  async importPaper(data: PaperImportRequest): Promise<PaperImportResponse> {
    return this.request('/api/papers/import', {
      method: 'POST',
      body: JSON.stringify(data),
    });
  }

  async getPaper(id: number): Promise<PaperResponse> {
    return this.request(`/api/papers/${id}`);
  }

  async getProjectPapers(
    projectId: number,
    skip = 0,
    limit = 100
  ): Promise<PaperListResponse> {
    return this.request(
      `/api/projects/${projectId}/papers?skip=${skip}&limit=${limit}`
    );
  }

  async deletePaper(id: number): Promise<void> {
    return this.request(`/api/papers/${id}`, { method: 'DELETE' });
  }

  // ========================================================================
  // 解析与抽取
  // ========================================================================

  async parsePaper(id: number, asyncMode = true): Promise<ParseTaskResponse> {
    const flag = asyncMode ? 'true' : 'false'
    return this.request(`/api/papers/${id}/parse?async_mode=${flag}`, { method: 'POST' });
  }

  async extractPaper(id: number): Promise<PaperExtractionResponse> {
    return this.request(`/api/papers/${id}/extract`, { method: 'POST' });
  }

  async getPaperExtraction(id: number): Promise<PaperExtractionResponse[]> {
    return this.request(`/api/papers/${id}/extraction`);
  }

  async getPaperNodes(id: number): Promise<DocumentNodeResponse[]> {
    return this.request(`/api/papers/${id}/nodes`);
  }

  async getPaperAssets(id: number): Promise<AssetResponse[]> {
    return this.request(`/api/papers/${id}/assets`);
  }

  async getPaperEvidences(id: number, dimension?: string): Promise<ExtractionEvidenceResponse[]> {
    const params = dimension ? `?dimension=${dimension}` : '';
    return this.request(`/api/papers/${id}/evidences${params}`);
  }

  async getPaperReferences(id: number): Promise<ReferenceResponse[]> {
    return this.request(`/api/papers/${id}/references`);
  }

  // ========================================================================
  // 对比与分析
  // ========================================================================

  async buildMatrix(projectId: number): Promise<MatrixResponse> {
    return this.request(`/api/projects/${projectId}/matrix/build`, {
      method: 'POST',
    });
  }

  async getMatrix(projectId: number): Promise<MatrixResponse> {
    return this.request(`/api/projects/${projectId}/matrix`);
  }

  async analyzeGap(
    projectId: number,
    data: GapAnalysisRequest
  ): Promise<GapAnalysisResponse> {
    return this.request(`/api/projects/${projectId}/gap-analysis`, {
      method: 'POST',
      body: JSON.stringify(data),
    });
  }

  // ========================================================================
  // RAG 检索
  // ========================================================================

  async indexProject(projectId: number): Promise<{ indexed_papers: number }> {
    return this.request(`/api/projects/${projectId}/rag/index`, {
      method: 'POST',
    });
  }

  async queryRAG(
    projectId: number,
    data: RAGQueryRequest
  ): Promise<RAGQueryResponse> {
    return this.request(`/api/projects/${projectId}/rag/query`, {
      method: 'POST',
      body: JSON.stringify(data),
    });
  }

  // ========================================================================
  // LLM 设置
  // ========================================================================

  async getLLMSettings(): Promise<LLMSettingsResponse> {
    return this.request('/api/settings/llm')
  }

  async saveLLMSettings(data: LLMSettingsRequest): Promise<LLMSettingsResponse> {
    return this.request('/api/settings/llm', {
      method: 'POST',
      body: JSON.stringify(data),
    })
  }

  async testLLMConnection(): Promise<LLMTestResponse> {
    return this.request('/api/settings/llm/test', { method: 'POST' })
  }

  // ========================================================================
  // 任务管理
  // ========================================================================

  async getTask(id: number): Promise<ParseTaskResponse> {
    return this.request(`/api/tasks/${id}`);
  }

  async getPaperTasks(paperId: number): Promise<ParseTaskResponse[]> {
    return this.request(`/api/papers/${paperId}/tasks`);
  }

  // ========================================================================
  // 笔记与标注
  // ========================================================================

  async getAnnotations(paperId: number): Promise<AnnotationResponse[]> {
    return this.request(`/api/papers/${paperId}/annotations`);
  }

  async createAnnotation(paperId: number, data: AnnotationCreate): Promise<AnnotationResponse> {
    return this.request(`/api/papers/${paperId}/annotations`, {
      method: 'POST',
      body: JSON.stringify(data),
    });
  }

  async updateAnnotation(paperId: number, annotationId: number, data: AnnotationUpdate): Promise<AnnotationResponse> {
    return this.request(`/api/papers/${paperId}/annotations/${annotationId}`, {
      method: 'PUT',
      body: JSON.stringify(data),
    });
  }

  async deleteAnnotation(paperId: number, annotationId: number): Promise<void> {
    return this.request(`/api/papers/${paperId}/annotations/${annotationId}`, {
      method: 'DELETE',
    });
  }

  // ========================================================================
  // 翻译
  // ========================================================================

  async translate(data: TranslateRequest): Promise<TranslateResponse> {
    return this.request('/api/translate', {
      method: 'POST',
      body: JSON.stringify(data),
    });
  }

  // ========================================================================
  // Vision / OCR
  // ========================================================================

  async visionAnalyzePaper(paperId: number, force = false): Promise<VisionAnalysisResponse> {
    return this.request(`/api/papers/${paperId}/vision-analyze?force=${force}`, {
      method: 'POST',
    });
  }

  async visionAnalyzeAsset(paperId: number, assetId: number): Promise<VisionAnalysisResult> {
    return this.request(`/api/papers/${paperId}/assets/${assetId}/vision-analyze`, {
      method: 'POST',
    });
  }

  async ocrAnalyzePaper(paperId: number, force = false): Promise<{ paper_id: number; analyzed: number; total_figures: number; message: string }> {
    return this.request(`/api/papers/${paperId}/ocr-analyze?force=${force}`, {
      method: 'POST',
    });
  }
}

// 导出单例
export const apiClient = new APIClient();
export default apiClient;
