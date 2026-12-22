import { chromium } from "@playwright/test";
import { mkdir } from "node:fs/promises";
import path from "node:path";

const baseUrl = "http://127.0.0.1:5173";
const screenshotDir = path.resolve("..", "docs", "screenshots");
await mkdir(screenshotDir, { recursive: true });

const browser = await chromium.launch({ headless: true });
const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });

await page.goto(`${baseUrl}/login`);
await page.screenshot({ path: path.join(screenshotDir, "login.png"), fullPage: true });

await page.getByLabel("Email").fill("browser.admin@example.com");
await page.getByLabel("Password").fill("SyntheticBrowserAdmin123!");
await page.getByRole("button", { name: "Sign in" }).click();
await page.waitForURL("**/");
await page.screenshot({ path: path.join(screenshotDir, "dashboard.png"), fullPage: true });

await page.getByRole("link", { name: "Candidate Profiles", exact: true }).click();
await page.getByRole("button", { name: "Create Profile" }).click();
await page.screenshot({ path: path.join(screenshotDir, "candidate-profile.png"), fullPage: true });

await page.getByRole("link", { name: "Job Descriptions", exact: true }).click();
await page.getByRole("button", { name: "Save Job" }).click();
await page.screenshot({ path: path.join(screenshotDir, "job-description.png"), fullPage: true });

await page.getByRole("link", { name: "Generate Resume", exact: true }).click();
await page.getByLabel("Candidate profile").selectOption({ index: 1 });
await page.getByLabel("Target job").selectOption({ index: 1 });
await page.getByRole("button", { name: "Start Generation" }).click();
await page.waitForURL(/\/resumes\/.+/, { timeout: 30_000 });
await page.waitForTimeout(4_000);
await page.screenshot({ path: path.join(screenshotDir, "generation-status.png"), fullPage: true });
await page.screenshot({ path: path.join(screenshotDir, "resume-preview-ats-review.png"), fullPage: true });

await page.getByRole("link", { name: "System Health", exact: true }).click();
await page.waitForURL("**/health");
await page.screenshot({ path: path.join(screenshotDir, "system-health.png"), fullPage: true });

await browser.close();
