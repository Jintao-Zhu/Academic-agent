# StructuraScholar Frontend

学术文献结构化分析 Agent - 前端应用

## 技术栈

- **框架**: React 18 + TypeScript
- **构建工具**: Vite
- **路由**: React Router v6
- **状态管理**: TanStack Query (React Query)
- **样式**: TailwindCSS
- **API 客户端**: 类型安全的 Fetch 封装

## 快速开始

### 安装依赖

```bash
npm install
```

### 开发模式

```bash
npm run dev
```

访问 http://localhost:3000

### 构建生产版本

```bash
npm run build
```

### 预览生产版本

```bash
npm run preview
```

## 项目结构

```
frontend/
├── src/
│   ├── api/
│   │   └── client.ts          # API 客户端
│   ├── types/
│   │   └── api.ts             # API 类型定义
│   ├── layouts/
│   │   └── RootLayout.tsx     # 全局布局
│   ├── pages/
│   │   ├── HomePage.tsx       # 首页
│   │   ├── ProjectsPage.tsx   # 项目列表
│   │   ├── ProjectDetailPage.tsx  # 项目详情
│   │   └── PaperDetailPage.tsx    # 论文详情
│   ├── providers/
│   │   └── QueryProvider.tsx  # React Query Provider
│   ├── router.tsx             # 路由配置
│   ├── main.tsx               # 入口文件
│   └── index.css              # 全局样式
├── index.html
├── vite.config.ts
├── tailwind.config.js
└── tsconfig.json
```

## 路由结构

- `/` - 首页
- `/projects` - 项目列表
- `/projects/:projectId` - 项目详情
- `/papers/:paperId` - 论文详情

## 设计系统

### 深色主题（默认）

项目默认使用深色主题，配色方案：

- 背景色: `hsl(222 47% 11%)`
- 主色调: `hsl(217 91% 60%)` (蓝色)
- 边框色: `hsl(217 33% 17%)`

### 设计 Token

所有颜色通过 CSS 变量定义，支持主题切换：

```css
--background
--foreground
--primary
--secondary
--accent
--border
```

## API 集成

API 客户端已配置类型安全，使用示例：

```typescript
import { apiClient } from '@/api/client'

// 获取项目列表
const projects = await apiClient.getProjects()

// 上传论文
const paper = await apiClient.uploadPaper(projectId, file)
```

详细文档见 `docs/FRONTEND_API_USAGE.md`

## 环境变量

创建 `.env` 文件：

```bash
VITE_API_BASE_URL=http://localhost:8000
```

## 开发规范

- 使用 TypeScript 严格模式
- 组件使用函数式组件 + Hooks
- 样式使用 TailwindCSS utility classes
- API 调用使用 React Query
- 路由使用 React Router v6

## 注意事项

1. 后端 API 需要在 `http://localhost:8000` 运行
2. Vite 已配置 `/api` 代理到后端
3. 深色主题通过 `<html class="dark">` 启用
4. 所有 API 类型与后端契约 v0.1.0 保持同步
