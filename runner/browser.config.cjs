const path = require("node:path");
const { defineConfig } = require(path.join(process.env.QA_NODE_MODULES, "@playwright/test"));

module.exports = defineConfig({
  testDir: __dirname,
  testMatch: "checks.browser.cjs",
  outputDir: path.join(process.env.QA_RUN_DIR, "results"),
  reporter: [["list"], ["json", { outputFile: path.join(process.env.QA_RUN_DIR, "report.json") }]],
  workers: 1,
  timeout: 15_000,
  use: { browserName: "chromium", baseURL: process.env.QA_DEMO_ORIGIN, viewport: { width: 800, height: 500 } },
});
