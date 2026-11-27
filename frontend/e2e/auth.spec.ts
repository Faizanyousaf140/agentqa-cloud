import { expect, test } from "@playwright/test";
import { PASSWORD, register, uniqueEmail } from "./helpers";

test("signed-out visitors are redirected to the login page", async ({ page }) => {
  await page.goto("/projects");
  await expect(page).toHaveURL(/\/login$/);
  await expect(page.getByRole("heading", { name: "Sign in" })).toBeVisible();
});

test("register, sign out, reject a wrong password, then sign in", async ({ page }) => {
  const email = uniqueEmail("auth");
  await register(page, "Ada Tester", email);
  await expect(page.getByText("No projects yet")).toBeVisible();
  await expect(page.getByText(email)).toBeVisible();

  await page.getByRole("button", { name: "Sign out" }).click();
  await expect(page).toHaveURL(/\/login$/);

  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Password").fill("definitely-wrong");
  await page.getByRole("button", { name: "Sign in" }).click();
  // Filter by text: Next.js also renders a hidden route announcer with role="alert".
  await expect(page.getByRole("alert").filter({ hasText: "Email or password is incorrect" })).toBeVisible();

  await page.getByLabel("Password").fill(PASSWORD);
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page.getByRole("heading", { name: "Dashboard" })).toBeVisible();
});

test("registration shows server-side validation messages next to the field", async ({ page }) => {
  await page.goto("/register");
  await page.getByLabel("Email").fill(uniqueEmail("weak"));
  await page.getByLabel("Password", { exact: true }).fill("password123");
  await page.getByRole("button", { name: "Create account" }).click();
  await expect(page.getByRole("alert").filter({ hasText: /common|entirely numeric|short/i })).toBeVisible();
  await expect(page).toHaveURL(/\/register$/);
});

test("the session survives a page reload", async ({ page }) => {
  await register(page, "Reload User", uniqueEmail("reload"));
  const cookies = await page.context().cookies();
  for (const name of ["agentqa_access", "agentqa_refresh"]) {
    expect(cookies.find((cookie) => cookie.name === name)?.httpOnly).toBe(true);
  }
  expect(await page.evaluate(() => [localStorage.getItem("agentqa.access"), localStorage.getItem("agentqa.refresh")])).toEqual([null, null]);
  await page.context().clearCookies({ name: "agentqa_access" });
  await page.reload();
  await expect(page.getByRole("heading", { name: "Dashboard" })).toBeVisible();
});
