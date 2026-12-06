# 机械夹具说明书生成 Agent

面向机械课程设计的**专用夹具说明书 AI 生成工具**：输入零件 + 工序需求，自动生成结构化的《专用夹具设计说明书》，支持大纲确认、逐章生成、溯源高亮、全文优化、导出 Word。

## 功能特性

- **一句话生成**：输入零件名称、工序名称、技术要求，自动产出完整说明书
- **大纲确认**：机器生成章节结构，人工确认后再逐章撰写
- **RAG 溯源**：每段正文挂来源锚点（文件 / 页码），可悬停核对出处
- **全文优化**：统一术语与格式，不改事实与结论
- **导出 .docx**：保留标题层级与溯源批注
- **预置范文库**：内置课程设计教材范例与成品模板，供生成参考

## 技术栈

| 层 | 技术 |
|---|---|
| 前端 | Next.js 14（App Router）+ TypeScript + Tailwind CSS |
| 后端 | FastAPI + SQLite + Chroma（向量检索） |
| 模型 | 阿里云百炼 DeepSeek（生成）+ 本地 fastembed（向量化，无需 Key） |

## 本地运行

### 前置要求

- Python 3.10+
- Node.js 18+

### 1. 启动后端（端口 8000）

```bash
cd backend
pip install -r requirements.txt
cp .env.example .env        # 编辑 .env，填入你的 LLM_API_KEY（阿里云百炼）
python -m uvicorn app.main:app --host 0.0.0.0 --port 8000
```

> 首次启动会自动下载本地 embedding 模型并入库预置范文，稍等片刻即可。

### 2. 启动前端（端口 3000）

```bash
cd frontend
npm install
npm run dev
```

浏览器打开 http://localhost:3000 ，用 `.env` 里 `INVITE_CODES` 配置的邀请码登录（默认 `dev123`）。

## 目录结构

```
backend/            # FastAPI 后端（API、RAG 检索、Agent 编排、docx 导出）
  app/              # 应用代码
  seed-data/        # 预置范文库与成品模板（首次启动自动入库）
  .env.example      # 环境变量模板
frontend/           # Next.js 前端
  app/              # 页面路由
  components/       # UI 组件
  lib/              # 工具库
```

## 许可证

仅用于学习与课程设计演示。
