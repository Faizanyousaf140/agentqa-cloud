const path = require("node:path");
const { expect, test } = require(path.join(process.env.QA_NODE_MODULES, "@playwright/test"));

test.afterEach(async ({ page }) => {
  await page.screenshot({ path: path.join(process.env.QA_RUN_DIR, "checkout.png"), timeout: 3000 });
});

test("checkout-browser-total", async ({ page }) => {
  await page.goto("/");
  await page.getByLabel("Quantity").fill("2");
  await page.getByRole("button", { name: "Get total" }).click();
  await expect(page.getByRole("status")).toHaveText("Total: $29.00");
});

test("checkout-browser-validation", async ({ page }) => {
  await page.goto("/");
  await page.getByLabel("Quantity").fill("11");
  await page.getByRole("button", { name: "Get total" }).click();
  await expect(page.getByRole("status")).toHaveText("Enter a quantity from 0 to 10.");
});
