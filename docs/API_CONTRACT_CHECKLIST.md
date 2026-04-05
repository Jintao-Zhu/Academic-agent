# API 契约冻结验收清单

## ✅ 已完成

### 1. OpenAPI Schema 导出
- [x] 生成 `openapi.json`（完整 API 规范）
- [x] 包含所有端点和数据模型

### 2. API 契约文档
- [x] `docs/API_CONTRACT.md` - 人类可读的契约文档
- [x] 7 个核心响应类型完整定义
  - [x] ProjectResponse
  - [x] PaperResponse
  - [x] ParseTaskResponse
  - [x] PaperExtractionResponse
  - [x] MatrixResponse
  - [x] GapAnalysisResponse
  - [x] RAGQueryResponse
- [x] 枚举类型定义（PaperStatus, SourceType, TaskType, TaskStatus）
- [x] 子类型定义（FieldWithProvenance, RAGSource 等）
- [x] API 端点清单（25+ 端点）
- [x] 版本控制策略

### 3. 前端类型定义
- [x] `frontend/src/types/api.ts` - TypeScript 类型定义
- [x] 所有枚举类型（4个）
- [x] 所有核心响应类型（7个）
- [x] 列表响应类型（2个）
- [x] 请求类型（4个）
- [x] 辅助类型（3个）
- [x] 错误类型（3个）

### 4. API 客户端
- [x] `frontend/src/api/client.ts` - 类型安全的 API 客户端
- [x] 项目管理方法（4个）
- [x] 论文管理方法（5个）
- [x] 解析与抽取方法（5个）
- [x] 对比与分析方法（3个）
- [x] RAG 检索方法（2个）
- [x] 任务管理方法（2个）
- [x] 统一错误处理

### 5. 使用文档
- [x] `docs/FRONTEND_API_USAGE.md` - 前端使用指南
- [x] 7 个核心功能示例
- [x] React Hook 示例（3个）
- [x] 类型安全说明
- [x] 错误处理示例
- [x] 注意事项

## 🔒 契约保证

### 不会变动的内容
- ✅ 7 个核心响应类型的必填字段
- ✅ 枚举值（除非新增）
- ✅ API 端点路径
- ✅ HTTP 方法

### 允许的变动（向后兼容）
- ✅ 新增可选字段
- ✅ 新增枚举值
- ✅ 新增 API 端点

### 禁止的变动（需升级版本）
- ❌ 删除或重命名字段
- ❌ 修改字段类型
- ❌ 删除枚举值
- ❌ 修改 API 端点路径

## 📦 交付物清单

```
Academic_Agent/
├── docs/
│   ├── API_CONTRACT.md          # ✅ API 契约文档
│   └── FRONTEND_API_USAGE.md    # ✅ 前端使用指南
├── frontend/
│   └── src/
│       ├── types/
│       │   └── api.ts           # ✅ TypeScript 类型定义
│       └── api/
│           └── client.ts        # ✅ API 客户端
└── openapi.json                 # ✅ OpenAPI 规范
```

## 🎯 验收标准

- [x] 所有核心类型有完整的 TypeScript 定义
- [x] 所有 API 端点有对应的客户端方法
- [x] 类型定义与后端 Pydantic schemas 一致
- [x] 文档包含完整的使用示例
- [x] 枚举值与后端保持同步
- [x] 日期时间字段统一为 ISO 8601 字符串
- [x] 可选字段正确标记为 `| null`

## 🚀 下一步

前端开发可以基于以下文件开始：
1. `frontend/src/types/api.ts` - 导入类型
2. `frontend/src/api/client.ts` - 使用 API 客户端
3. `docs/FRONTEND_API_USAGE.md` - 参考示例

**契约已冻结，前端开发期间接口不再变动。**
