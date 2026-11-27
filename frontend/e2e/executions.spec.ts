import { expect, test } from "@playwright/test";
import { createProject, register, uniqueEmail } from "./helpers";

test("run an approved bundled check and inspect its failure evidence", async ({ page }) => {
  test.setTimeout(60_000);
  await register(page, "Execution QA", uniqueEmail("execution"));
  await createProject(page, "Demo checkout checks");
  await page.getByRole("tab", { name: /Test cases/ }).click();
  await page.getByRole("button", { name: "New test case" }).first().click();
  const form = page.getByRole("dialog", { name: "New test case" });
  await form.getByLabel("Title", { exact: true }).fill("Empty cart has no shipping charge");
  await form.getByLabel("Execution check").selectOption("checkout-api-empty");
  await form.getByLabel("Step 1", { exact: true }).fill("Request a checkout quote with zero items.");
  await form.getByLabel("Expected result").fill("The total is zero.");
  await form.getByRole("button", { name: /Create test case/ }).click();

  const review = page.getByRole("dialog", { name: "Test case details" });
  await expect(review.getByText("Draft", { exact: true })).toBeVisible();
  await expect(review.getByRole("button", { name: "Run approved check" })).toHaveCount(0);
  await review.getByRole("button", { name: "Approve", exact: true }).click();
  await review.getByRole("button", { name: "Run approved check" }).click();

  const run = page.getByRole("dialog", { name: "Execution details" });
  await expect(run.getByText("Failed", { exact: true })).toBeVisible({ timeout: 45_000 });
  await expect(run.getByRole("heading", { name: "Failure analysis" })).toBeVisible();
  await expect(run.getByRole("blockquote")).toContainText("AssertionError");
  await expect(run.getByRole("heading", { name: "Runner logs" })).toBeVisible();
});

test("capture a screenshot from an approved Playwright check", async ({ page }) => {
  test.setTimeout(60_000);
  await register(page, "Browser QA", uniqueEmail("browser-check"));
  await createProject(page, "Checkout browser checks");
  await page.getByRole("tab", { name: /Test cases/ }).click();
  await page.getByRole("button", { name: "New test case" }).first().click();
  const form = page.getByRole("dialog", { name: "New test case" });
  await form.getByLabel("Title", { exact: true }).fill("Checkout total is displayed");
  await form.getByLabel("Execution check").selectOption("checkout-browser-total");
  await form.getByLabel("Step 1", { exact: true }).fill("Open the checkout and request a quote for two items.");
  await form.getByLabel("Expected result").fill("The total is $29.00.");
  await form.getByRole("button", { name: /Create test case/ }).click();

  const review = page.getByRole("dialog", { name: "Test case details" });
  await review.getByRole("button", { name: "Approve", exact: true }).click();
  await review.getByRole("button", { name: "Run approved check" }).click();
  const run = page.getByRole("dialog", { name: "Execution details" });
  await expect(run.getByText("Passed", { exact: true })).toBeVisible({ timeout: 50_000 });
  const screenshot = run.getByRole("img", { name: "Demo checkout captured during the check" });
  await expect(screenshot).toBeVisible();
  await expect(screenshot).toHaveJSProperty("naturalWidth", 800);
});
