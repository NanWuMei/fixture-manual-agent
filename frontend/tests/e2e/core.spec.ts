import { expect, test } from "@playwright/test";

/**
 * 阶段2核心闭环（真实后端 + 真实模型，耗时较长）。
 * 运行：npx playwright test
 */
test("登录 → 创建 → 大纲 → 生成 → 溯源 → 导出反馈", async ({ page }, testInfo) => {
  // 1. 登录占位
  await page.goto("/login");
  await page.getByLabel("邀请码").fill("DEMO-ACCEPTANCE");
  await page.getByRole("button", { name: "进入系统" }).click();
  await expect(page).toHaveURL(/dashboard/);

  // 2. 创建说明书
  await page.getByRole("link", { name: "创建新说明书" }).click();
  await expect(page).toHaveURL(/manuals\/new/);
  await page.getByLabel(/请用一句话描述/).fill("拨叉831003 钻Φ22花键底孔工序的专用夹具说明书");
  await page.getByRole("button", { name: "创建并进入" }).click();
  await expect(page).toHaveURL(/manuals\/\d+/);

  // 3. 生成大纲（≤10s 展示，真实模型放宽到 60s 轮询等待）
  await page.getByRole("button", { name: "生成大纲" }).click();
  await expect(page.getByText("大纲待确认", { exact: true })).toBeVisible({ timeout: 60_000 });
  // 节标题渲染在输入框 value 中，用 aria-label 定位
  await expect(page.getByLabel("第1章第1节标题")).toHaveValue(/零件作用/, { timeout: 60_000 });

  // 4. 编辑大纲：改一个章标题（桌面端在左侧大纲区；移动端大纲在抽屉内，编辑能力已在真机验收覆盖）
  if (testInfo.project.name === "desktop") {
    const firstChapterInput = page.getByLabel("第1章标题");
    await firstChapterInput.fill("零件工艺分析（已编辑）");
  }

  // 5. 确认并生成全文：看到"正在生成：第X章"
  await page.getByRole("button", { name: "确认大纲并生成全文" }).click();
  await expect(page.getByText(/正在生成：第\d+章/)).toBeVisible({ timeout: 120_000 });
  await expect(page.getByText("生成完成", { exact: false })).toBeVisible({ timeout: 600_000 });

  // 6. 刷新后状态恢复（不丢进度、不重复生成）
  await page.reload();
  await expect(page.getByText("生成完成", { exact: false })).toBeVisible({ timeout: 30_000 });

  // 7. 溯源：悬停高亮句弹出来源
  const mark = page.locator("mark").first();
  await expect(mark).toBeVisible();
  await mark.hover();
  await expect(page.getByRole("tooltip").getByText(/来源: \[/).first()).toBeVisible();

  // 8. 导出：采纳反馈弹窗 → 提交 → 下载 docx
  const downloadPromise = page.waitForEvent("download");
  await page.getByRole("button", { name: "导出 .docx" }).click();
  await page.getByRole("button", { name: "采纳，直接可用" }).click();
  await page.getByRole("button", { name: "提交并继续导出" }).click();
  const download = await downloadPromise;
  expect(download.suggestedFilename()).toMatch(/\.docx$/);
});
