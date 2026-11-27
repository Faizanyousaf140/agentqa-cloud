import { expect, test } from "@playwright/test";
import { createProject, register, uniqueEmail } from "./helpers";

const REQUIREMENT = "The checkout must display the order total before payment.";
const CRITERION = "The displayed total includes shipping.";
const SOURCE = `# Checkout\n- ${REQUIREMENT}\n  Acceptance criteria: ${CRITERION}\n`;

test("analyze a document, generate a linked draft, and approve it", async ({ page }) => {
  await register(page, "Requirements QA", uniqueEmail("requirements"));
  await createProject(page, "Checkout traceability");
  await page.getByRole("tab", { name: /Documents/ }).click();
  await page.getByLabel("Upload requirement documents").setInputFiles({
    name: "checkout.md",
    mimeType: "text/markdown",
    buffer: Buffer.from(SOURCE),
  });
  await expect(page.getByRole("row", { name: /checkout\.md/ })).toContainText("Processed");

  await page.getByRole("tab", { name: "Requirements" }).click();
  await page.getByRole("button", { name: "Analyze document", exact: true }).click();
  await page.getByRole("dialog", { name: "Analyze document" }).getByRole("button", { name: "Analyze checkout.md" }).click();
  await page.getByRole("link", { name: REQUIREMENT, exact: true }).click();

  const requirement = page.getByRole("dialog", { name: "Requirement details" });
  await expect(requirement.getByRole("blockquote")).toContainText(REQUIREMENT);
  await expect(requirement.getByRole("listitem").filter({ hasText: CRITERION })).toBeVisible();
  await requirement.getByRole("button", { name: "Generate test cases" }).click();
  await expect(requirement.getByText("1 new draft")).toBeVisible();
  await requirement.getByRole("link", { name: "View linked test cases (1)" }).click();

  await page.getByRole("button", { name: `Verify ${CRITERION.slice(0, -1)}` }).click();
  const testCase = page.getByRole("dialog", { name: "Test case details" });
  await expect(testCase.getByRole("blockquote")).toHaveText(CRITERION);
  await expect(testCase.getByText("Rule-based", { exact: true })).toBeVisible();
  await expect(testCase.getByText("Draft", { exact: true })).toBeVisible();
  await testCase.getByRole("button", { name: "Approve", exact: true }).click();
  await expect(testCase.getByText("Approved", { exact: true })).toBeVisible();

  await testCase.getByRole("link", { name: /^REQ-\d+$/ }).click();
  await expect(page.getByRole("dialog", { name: "Requirement details" })).toContainText(REQUIREMENT);
});
