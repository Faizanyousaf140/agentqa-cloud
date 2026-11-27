import { expect, test } from "@playwright/test";
import { createProject, register, uniqueEmail } from "./helpers";

test("project, document upload and test case review workflow", async ({ page }) => {
  await register(page, "Grace QA", uniqueEmail("flow"));
  await createProject(page, "Checkout service");

  // ---- documents ----
  await page.getByRole("tab", { name: /Documents/ }).click();
  await expect(page.getByText("No documents yet")).toBeVisible();

  await page.getByLabel("Upload requirement documents").setInputFiles({
    name: "requirements.md",
    mimeType: "text/markdown",
    buffer: Buffer.from("# REQ-1\nA user can reset their password by email."),
  });
  const row = page.getByRole("row", { name: /requirements\.md/ });
  await expect(row).toContainText("Processed");

  await row.getByRole("button", { name: "View text" }).click();
  await expect(page.getByRole("dialog")).toContainText("reset their password by email");
  await page.keyboard.press("Escape");

  // Unsupported files are refused with a clear reason and nothing is stored.
  await page.getByLabel("Upload requirement documents").setInputFiles({
    name: "malware.exe",
    mimeType: "application/octet-stream",
    buffer: Buffer.from("MZ not really"),
  });
  await expect(page.getByRole("alert").filter({ hasText: "malware.exe" })).toContainText("Unsupported file type");
  await expect(page.getByRole("row", { name: /malware\.exe/ })).toHaveCount(0);

  // A text file renamed to .pdf is rejected by content, not by name.
  await page.getByLabel("Upload requirement documents").setInputFiles({
    name: "fake.pdf",
    mimeType: "application/pdf",
    buffer: Buffer.from("I am plain text pretending to be a PDF"),
  });
  await expect(page.getByRole("alert").filter({ hasText: "fake.pdf" })).toContainText("not a valid PDF");

  // ---- test cases ----
  await page.getByRole("tab", { name: /Test cases/ }).click();
  await expect(page.getByText("No test cases yet")).toBeVisible();
  await page.getByRole("button", { name: "New test case" }).first().click();

  const form = page.getByRole("dialog");
  await form.getByRole("button", { name: "Create test case" }).click(); // empty submit
  await expect(form.getByText("Enter a title.")).toBeVisible();
  await expect(form.getByText("Add at least one step.")).toBeVisible();

  await form.getByLabel("Title").fill("Reset link expires after 24 hours");
  await form.getByLabel("Type").selectOption("boundary");
  await form.getByLabel("Related requirement").fill("REQ-1");
  await form.getByLabel("Step 1", { exact: true }).fill("Request a password reset email");
  await form.getByRole("button", { name: "Add step" }).click();
  await form.getByLabel("Step 2", { exact: true }).fill("Open the link after 24 hours");
  await form.getByLabel("Expected result").fill("The link is rejected and the user can request a new one");
  await form.getByRole("button", { name: "Create test case" }).click();

  // The review sheet opens on the new test case.
  const sheet = page.getByRole("dialog", { name: "Test case details" });
  await expect(sheet).toContainText("TC-0001");
  await expect(sheet).toContainText("Draft");
  await expect(sheet.getByRole("listitem")).toHaveCount(2);

  await sheet.getByRole("button", { name: "Approve" }).click();
  await expect(sheet).toContainText("Approved");
  await expect(sheet.getByRole("button", { name: "Approve" })).toHaveCount(0);

  // Editing approved content sends it back to draft.
  await sheet.getByRole("button", { name: "Edit" }).click();
  const edit = page.getByRole("dialog", { name: /Edit TC-0001/ });
  await expect(edit).toContainText("returns it to draft");
  await edit.getByLabel("Title").fill("Reset link expires after exactly 24 hours");
  await edit.getByRole("button", { name: "Save changes" }).click();
  await expect(sheet).toContainText("Draft");
  await expect(sheet).toContainText("exactly 24 hours");

  await sheet.getByLabel("Review note (optional)").fill("Boundary is unclear");
  await sheet.getByRole("button", { name: "Reject" }).click();
  await expect(sheet).toContainText("Rejected");
  await expect(sheet).toContainText("Boundary is unclear");
  await sheet.getByRole("button", { name: "Close" }).click();

  // List filters and the dashboard reflect the real state.
  await page.getByLabel("Filter by status").selectOption("rejected");
  await expect(page.getByRole("row", { name: /TC-0001/ })).toBeVisible();
  await page.getByLabel("Filter by status").selectOption("approved");
  await expect(page.getByText("No test cases match these filters")).toBeVisible();

  await page.getByRole("link", { name: "Dashboard" }).click();
  await expect(page.getByRole("row", { name: /Checkout service/ })).toContainText("0 of 1");

  // ---- delete ----
  await page.getByRole("link", { name: "Projects", exact: true }).click();
  await page.getByRole("link", { name: /Checkout service/ }).click();
  await page.getByRole("button", { name: "Delete project" }).click();
  await page.getByRole("dialog").getByRole("button", { name: "Delete project" }).click();
  await expect(page).toHaveURL(/\/projects$/);
  await expect(page.getByText("Create your first project")).toBeVisible();
});

test("one user cannot open another user's project", async ({ browser }) => {
  const alice = await browser.newPage();
  await register(alice, "Alice", uniqueEmail("alice"));
  const projectPath = await createProject(alice, "Alice private project");

  const bob = await browser.newPage();
  await register(bob, "Bob", uniqueEmail("bob"));
  await bob.goto(projectPath);
  await expect(bob.getByText("Project not found")).toBeVisible();
  await expect(bob.getByText("Alice private project")).toHaveCount(0);
  await bob.goto(`${projectPath}/testcases`);
  await expect(bob.getByText("Project not found")).toBeVisible();
});
