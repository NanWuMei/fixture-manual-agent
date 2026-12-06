import { defineConfig, devices } from "@playwright/test";

/**
 * 核心闭环 e2e：登录占位 → 创建 → 生成大纲 → 确认生成 → 逐章进度 → 溯源弹窗 → 导出反馈 → 下载 docx。
 * 前置：后端 (:8000) 已启动且预置知识库就绪；前端 dev (:3000) 或 preview。
 */
export default defineConfig({
  testDir: "./tests/e2e",
  timeout: 1_800_000, // 真实模型生成 + 移动视口较慢，放宽到 30 分钟
  retries: 0,
  use: {
    baseURL: process.env.FRONTEND_URL ?? "http://localhost:3000",
    trace: "retain-on-failure",
  },
  projects: [
    { name: "desktop", use: { ...devices["Desktop Chrome"], viewport: { width: 1280, height: 800 } } },
    { name: "mobile", use: { ...devices["Desktop Chrome"], viewport: { width: 390, height: 844 } } },
  ],
});
