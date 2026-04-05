# LLM 集成使用指南

## 概述

StructuraScholar 已集成真实 LLM 能力，支持：
- **4D 抽取**：Problem/Method/Datasets/Metrics
- **Gap 分析**：研究空白识别
- **RAG 问答**：基于检索的智能回答

## 配置

### 1. Mock 模式（默认，用于测试）
```bash
export LLM_PROVIDER=mock
```

### 2. 通义千问（Qwen）
```bash
export LLM_PROVIDER=qwen
export LLM_API_KEY=sk-your-dashscope-api-key
export LLM_BASE_URL=https://dashscope.aliyuncs.com/compatible-mode/v1
export LLM_MODEL=qwen-plus
```

### 3. OpenAI 兼容接口
```bash
export LLM_PROVIDER=openai
export LLM_API_KEY=sk-your-api-key
export LLM_BASE_URL=https://api.openai.com/v1
export LLM_MODEL=gpt-4
```

## 功能说明

### 4D 抽取
调用 `POST /api/papers/{paper_id}/extract` 时自动使用 LLM：
- 输入：论文全文
- 输出：结构化 JSON（problem/method/datasets/metrics）
- 失败兜底：返回 `version: v2-fallback`，不会崩溃

### Gap 分析
调用 `POST /api/projects/{project_id}/gap-analysis` 时：
- 规则分析 + LLM 深度分析
- 返回 `llm_summary` 字段（总体摘要）
- `potential_gaps` 包含 LLM 识别的研究空白

### RAG 问答
调用 `POST /api/projects/{project_id}/rag/query` 时：
- 检索相关文档片段
- LLM 生成自然语言回答
- 附带 sources 溯源信息

## 验收标准

✅ **格式稳定**：同一论文重复抽取，字段完整
✅ **失败兜底**：超时/解析失败时返回 fallback，不崩溃
✅ **状态区分**：
- `version: v2` - 抽取成功
- `version: v2-fallback` - 抽取失败
- `confidence: 0.0` - Mock 或失败

## 测试

```bash
# 运行 LLM 客户端测试
pytest tests/test_llm_client.py -v

# 测试 4D 抽取 API
pytest tests/test_extraction_api.py -v

# 测试 Gap 分析 API
pytest tests/test_gap_analysis_api.py -v

# 测试 RAG API
pytest tests/test_rag_api.py -v
```

## 依赖安装

```bash
pip install openai>=1.0.0
```

## 注意事项

1. **API Key 安全**：不要提交 `.env` 文件到 Git
2. **超时设置**：默认 30 秒，可通过 `LLM_TIMEOUT` 调整
3. **重试次数**：默认 2 次，可通过 `LLM_MAX_RETRIES` 调整
4. **成本控制**：生产环境建议监控 API 调用量
