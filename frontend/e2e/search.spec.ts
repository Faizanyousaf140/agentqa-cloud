import { expect, test } from "@playwright/test";
import { createProject, register, uniqueEmail } from "./helpers";

const AUTH_DOC = `# Authentication
REQ-AUTH-2: After 5 consecutive failed login attempts the account is locked for 15 minutes.

REQ-AUTH-3: A password reset link is emailed to the user and expires after 24 hours.
`;
const PAY_DOC = `# Payment
REQ-PAY-2: A card is charged exactly once per order, even if the customer double-clicks the pay button.
`;

test("documents are indexed in the background and can be searched with citations", async ({ page }) => {
  await register(page, "Search QA", uniqueEmail("search"));
  await createProject(page, "Search project");
  await page.getByRole("tab", { name: /Documents/ }).click();

  await page.getByLabel("Upload requirement documents").setInputFiles([
    { name: "auth-requirements.md", mimeType: "text/markdown", buffer: Buffer.from(AUTH_DOC) },
    { name: "payment-requirements.md", mimeType: "text/markdown", buffer: Buffer.from(PAY_DOC) },
  ]);

  // Processing happens in a worker, so the page keeps checking until both are searchable.
  for (const name of [/auth-requirements\.md/, /payment-requirements\.md/]) {
    const row = page.getByRole("row", { name });
    await expect(row).toContainText("Processed");
    await expect(row).toContainText("Indexed");
    await expect(row).toContainText("passage");
  }

  await page.getByLabel("Search question").fill("account locked after failed login attempts");
  await page.getByRole("button", { name: "Search", exact: true }).click();

  const results = page.getByRole("list").filter({ has: page.getByText(/^Passage \d+, characters/) });
  const top = results.getByRole("listitem").first();
  await expect(top).toContainText("auth-requirements.md");
  await expect(top).toContainText("REQ-AUTH-2");
  await expect(top).toContainText(/Passage \d+, characters [\d,]+ to [\d,]+/);
  await expect(top).toContainText(/Relevance 0\.\d\d/);
  await expect(page.getByText("matches shared words, not meaning")).toBeVisible();

  // A question the documents cannot answer returns nothing instead of unrelated text.
  await page.getByLabel("Search question").fill("how to bake sourdough bread");
  await page.getByRole("button", { name: "Search", exact: true }).click();
  await expect(page.getByText(/No passages match .*sourdough/)).toBeVisible();
  await expect(page.getByText(/^Passage \d+, characters/)).toHaveCount(0);
});

test("search never reaches another user's documents", async ({ browser }) => {
  const alice = await browser.newPage();
  await register(alice, "Alice", uniqueEmail("alice-s"));
  await createProject(alice, "Alice docs");
  await alice.getByRole("tab", { name: /Documents/ }).click();
  await alice.getByLabel("Upload requirement documents").setInputFiles({ name: "secret-plan.md", mimeType: "text/markdown", buffer: Buffer.from(AUTH_DOC) });
  await expect(alice.getByRole("row", { name: /secret-plan\.md/ })).toContainText("Indexed");

  const bob = await browser.newPage();
  await register(bob, "Bob", uniqueEmail("bob-s"));
  await createProject(bob, "Bob docs");
  await bob.getByRole("tab", { name: /Documents/ }).click();
  await bob.getByLabel("Upload requirement documents").setInputFiles({ name: "bobs-notes.md", mimeType: "text/markdown", buffer: Buffer.from(PAY_DOC) });
  await expect(bob.getByRole("row", { name: /bobs-notes\.md/ })).toContainText("Indexed");

  await bob.getByLabel("Search question").fill("account locked after failed login attempts");
  await bob.getByRole("button", { name: "Search", exact: true }).click();
  await expect(bob.getByText(/No passages match/)).toBeVisible();
  await expect(bob.getByText("secret-plan.md")).toHaveCount(0);
});
