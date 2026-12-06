# 机械夹具说明书生成 · 前端（阶段 2）

Next.js 14（App Router）+ TypeScript strict + Tailwind CSS + Lucide 图标。
复用第 1 阶段后端 API 契约（`/api/v1`），本目录纯前端，不改后端接口。

## 启动与联调

前置：后端已在 `http://localhost:8000` 运行（见 `../backend` README 段落）。

```bash
npm install
npm run dev        # http://localhost:3000
```

> 注意：`next dev` 运行期间不要执行 `next build`（两者共用 `.next` 目录会导致静态 chunk 404、页面假死）；改完代码后用户侧需硬刷新（Ctrl+Shift+R）一次。

- 前端通过 Next.js rewrites 把 `/api/*` 同源代理到后端（`next.config.mjs`，可用 `BACKEND_URL` 覆盖）。
- 登录已接通真实鉴权（阶段 3）：`/login` 调 `POST /api/v1/auth/login` 换发签名 token，存 localStorage，后续请求带 `Authorization: Bearer`；后端同时写 HttpOnly Cookie。

## 页面

| 路径 | 说明 |
|---|---|
| `/login` | 邀请码占位登录（学生/指导教师/超管演示角色） |
| `/dashboard` | 说明书卡片列表（状态徽标 + 10s 轮询） |
| `/manuals/new` | 两步创建向导：描述需求 → 关联参考文档 |
| `/manuals/[id]` | 三栏编辑器：章节导航 / 正文溯源高亮 /（右侧对话面板 M3 预留） |
| `/team` | 团队角色（仅超管/教师可见，学生隐藏） |

工具栏：生成大纲 / 确认并生成全文 / 失败继续生成 / 一键全局优化（弹窗显示统一术语、修正格式条数）/ 复制全文 / 导出 .docx（导出前采纳/拒绝反馈弹窗，埋点 1202）。

## 状态与流式

- 后端状态 → 前端统一状态映射见 `lib/status.ts`（含 disconnected 恢复语义）。
- SSE 走 Fetch Streaming（POST + ReadableStream），断线/刷新后按 `manual_id` 调 `GET /manuals/{id}` 恢复，不重建任务；已生成章节后端跳过（断点续跑）。
- 生成中防重复提交（`runningRef` + 按钮禁用）。

## 质量门槛

```bash
npm run lint        # ESLint (next/core-web-vitals)
npm run typecheck   # tsc --noEmit (strict)
npm test            # Vitest + RTL：状态映射 / 错误归一化 / 大纲树操作
npm run build       # next build
npx playwright test # 核心闭环 e2e（需真实后端，桌面+390px 两档视口）
```

## 环境变量

| 变量 | 默认 | 说明 |
|---|---|---|
| `BACKEND_URL` | `http://localhost:8000` | rewrites 代理目标（第 3 阶段部署注入） |
| `NEXT_PUBLIC_API_BASE` | `""`（同源） | **SSE 直连地址**：Next.js dev 的 rewrites 代理会缓冲流式响应，开发环境必须在 `.env.local` 设为 `http://localhost:8000`（后端已开 CORS）；密钥严禁使用 `NEXT_PUBLIC_` 前缀 |

## 目录

```text
app/                 # 路由页面（login/dashboard/manuals/new/manuals/[id]/team）
components/layout/   # 导航栏
components/ui/       # Modal / StatusBadge
components/manual/   # OutlineTree / ChapterView / FeedbackModal / OptimizeModal / ManualWorkspace
lib/                 # api(AppError 归一化) / stream(SSE) / auth / status / outline(纯函数) / types
tests/               # Vitest 单测
tests/e2e/           # Playwright 核心闭环
```

## 第 3 阶段预留（本阶段不实现）

- `output: "standalone"`、构建时 `BACKEND_URL` 注入（rewrites 已同源代理，改造点仅配置）。
