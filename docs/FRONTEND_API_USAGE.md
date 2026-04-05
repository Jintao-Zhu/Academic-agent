# 前端 API 使用指南

## 安装

```bash
cd frontend
npm install
```

## 配置

创建 `.env` 文件：

```bash
VITE_API_BASE_URL=http://localhost:8000
```

## 使用示例

### 1. 创建项目

```typescript
import { apiClient } from '@/api/client';

const project = await apiClient.createProject({
  name: '强化学习综述项目',
});

console.log(project.id); // 1
```

### 2. 上传论文

```typescript
const file = document.querySelector('input[type="file"]').files[0];

const paper = await apiClient.uploadPaper(projectId, file, '论文标题');

console.log(paper.status); // "uploaded"
```

### 3. 解析论文

```typescript
// 触发解析
const task = await apiClient.parsePaper(paperId);

// 轮询任务状态
const checkTask = async () => {
  const task = await apiClient.getTask(taskId);
  if (task.status === 'success') {
    console.log('解析完成');
  } else if (task.status === 'failed') {
    console.error('解析失败:', task.error_message);
  } else {
    setTimeout(checkTask, 2000); // 2秒后重试
  }
};

checkTask();
```

### 4. 4D 抽取

```typescript
const extraction = await apiClient.extractPaper(paperId);

console.log(extraction.problem.text); // "如何提高样本效率"
console.log(extraction.method.text); // "基于模型的强化学习"
console.log(extraction.confidence); // "0.85"
```

### 5. 对比矩阵

```typescript
const matrix = await apiClient.getMatrix(projectId);

matrix.rows.forEach((row) => {
  const paper = matrix.papers.find((p) => p.paper_id === row.paper_id);
  console.log(`${paper.title}:`);
  console.log(`  问题: ${row.cells.problem}`);
  console.log(`  方法: ${row.cells.method}`);
});
```

### 6. Gap 分析

```typescript
const gap = await apiClient.analyzeGap(projectId, {
  dimensions: ['problem', 'method'],
  topic: '实时性',
});

console.log('已覆盖:', gap.covered_directions);
console.log('缺失:', gap.missing_directions);
console.log('研究空白:', gap.potential_gaps);
console.log('LLM 摘要:', gap.llm_summary);
```

### 7. RAG 问答

```typescript
// 先构建索引
await apiClient.indexProject(projectId);

// 提问
const result = await apiClient.queryRAG(projectId, {
  question: '什么是深度强化学习？',
  top_k: 5,
});

console.log('回答:', result.answer);
result.sources.forEach((src) => {
  console.log(`来源: ${src.paper_title} (p${src.page}), 相似度: ${src.score}`);
});
```

## React Hook 示例

### useProject

```typescript
import { useState, useEffect } from 'react';
import { apiClient } from '@/api/client';
import type { ProjectResponse } from '@/types/api';

export function useProject(id: number) {
  const [project, setProject] = useState<ProjectResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    apiClient
      .getProject(id)
      .then(setProject)
      .catch((e) => setError(e.message))
      .finally(() => setLoading(false));
  }, [id]);

  return { project, loading, error };
}
```

### usePapers

```typescript
export function usePapers(projectId: number) {
  const [papers, setPapers] = useState<PaperResponse[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    apiClient
      .getProjectPapers(projectId)
      .then((res) => setPapers(res.items))
      .finally(() => setLoading(false));
  }, [projectId]);

  return { papers, loading };
}
```

### useRAG

```typescript
export function useRAG(projectId: number) {
  const [answer, setAnswer] = useState('');
  const [sources, setSources] = useState<RAGSource[]>([]);
  const [loading, setLoading] = useState(false);

  const query = async (question: string) => {
    setLoading(true);
    try {
      const result = await apiClient.queryRAG(projectId, { question });
      setAnswer(result.answer);
      setSources(result.sources);
    } finally {
      setLoading(false);
    }
  };

  return { answer, sources, loading, query };
}
```

## 类型安全

所有 API 调用都是类型安全的：

```typescript
// ✅ 类型正确
const paper: PaperResponse = await apiClient.getPaper(1);
console.log(paper.status); // PaperStatus

// ❌ 类型错误（编译时报错）
console.log(paper.invalid_field); // Property 'invalid_field' does not exist
```

## 错误处理

```typescript
try {
  const paper = await apiClient.getPaper(999);
} catch (error) {
  if (error instanceof Error) {
    console.error('API 错误:', error.message);
  }
}
```

## 注意事项

1. **文件上传**：使用 `FormData`，不是 JSON
2. **日期时间**：后端返回 ISO 8601 字符串，需要转换为 `Date` 对象
3. **枚举值**：使用导入的枚举类型，不要硬编码字符串
4. **轮询**：解析/抽取任务是异步的，需要轮询状态

## 完整示例项目

参考 `frontend/examples/` 目录中的完整示例。
