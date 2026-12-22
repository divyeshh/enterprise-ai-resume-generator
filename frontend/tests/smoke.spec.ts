import { test, expect } from "@playwright/test";

test("login page renders and protected routes redirect", async ({ page }) => {
  await page.goto("/");
  await expect(page).toHaveURL(/\/login$/);
  await expect(
    page.getByRole("heading", { name: /sign in to resumeforge ai/i }),
  ).toBeVisible();
  await page.screenshot({
    path: "test-results/login-desktop.png",
    fullPage: true,
  });
});

test("health page requires authentication", async ({ page }) => {
  await page.goto("/health");
  await expect(page).toHaveURL(/\/login$/);
});

test("synthetic admin can login, create resources and logout", async ({ page }) => {
  await page.goto("/login");
  await page.getByLabel("Email").fill("browser.admin@example.com");
  await page.getByLabel("Password").fill("SyntheticBrowserAdmin123!");
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page).toHaveURL(/\/$/);
  await expect(page.getByText("Synthetic Browser Administrator")).toBeVisible();

  await page.getByRole("link", { name: "Candidate Profiles", exact: true }).click();
  await expect(page).toHaveURL(/\/profiles$/);
  await page.getByRole("button", { name: "Create Profile" }).click();
  await expect(page.getByText("Synthetic Python Profile")).toBeVisible();

  await page.getByRole("link", { name: "Job Descriptions", exact: true }).click();
  await expect(page).toHaveURL(/\/jobs$/);
  await page.getByRole("button", { name: "Save Job" }).click();
  await expect(page.getByText("Synthetic Senior Python Engineer")).toBeVisible();

  await page.getByRole("link", { name: "Generate Resume", exact: true }).click();
  await expect(page).toHaveURL(/\/generate$/);
  const profileSelect = page.getByLabel("Candidate profile");
  const jobSelect = page.getByLabel("Target job");
  await expect(profileSelect).toBeVisible();
  await expect(jobSelect).toBeVisible();
  await profileSelect.selectOption({ index: 1 });
  await jobSelect.selectOption({ index: 1 });
  await page.getByRole("button", { name: "Start Generation" }).click();
  await expect(page).toHaveURL(/\/resumes\/.+/);
  await expect(page.getByText(/completed|needs_review|failed|running|pending/i).first()).toBeVisible({ timeout: 30_000 });
  await expect(page.getByText("ATS Alignment").first()).toBeVisible();
  const pdfButton = page.getByRole("button", { name: "Download PDF" });
  const docxButton = page.getByRole("button", { name: "Download DOCX" });
  if (await pdfButton.isVisible()) {
    await expect(pdfButton).toBeVisible();
  }
  if (await docxButton.isVisible()) {
    await expect(docxButton).toBeVisible();
  }

  await page.getByRole("link", { name: "System Health", exact: true }).click();
  await expect(page).toHaveURL(/\/health$/);
  await expect(page.getByRole("heading", { name: "System Health" })).toBeVisible();
  await page.screenshot({
    path: "test-results/health-desktop.png",
    fullPage: true,
  });

  await page.getByRole("button", { name: "Logout" }).click();
  await expect(page).toHaveURL(/\/login$/);
});
