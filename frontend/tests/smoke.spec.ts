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
  test.skip(true, "Requires a dedicated mock-LLM backend database.");
  await page.goto("/login");
  await page.getByLabel("Email").fill("phase8.admin@example.com");
  await page.getByLabel("Password").fill("SyntheticAdmin123!");
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page).toHaveURL(/\/$/);
  await expect(page.getByText("Synthetic Administrator")).toBeVisible();

  await page.getByRole("link", { name: "Candidate Profiles", exact: true }).click();
  await expect(page).toHaveURL(/\/profiles$/);
  await page.getByRole("button", { name: "Create Profile" }).click();
  await expect(page.getByText("Synthetic Python Profile")).toBeVisible();

  await page.getByRole("link", { name: "Job Descriptions", exact: true }).click();
  await expect(page).toHaveURL(/\/jobs$/);
  await page.getByRole("button", { name: "Save Job" }).click();
  await expect(page.getByText("Synthetic Senior Python Engineer")).toBeVisible();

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
