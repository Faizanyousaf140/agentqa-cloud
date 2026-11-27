import { defineConfig, devices } from "@playwright/test";

/**
 * End-to-end tests run a real browser against a RUNNING stack:
 *   backend  -> http://localhost:8000  (Django, with a database)
 *   frontend -> http://localhost:3000  (next start)
 * Start both first (see the README), then run `npm run test:e2e`.
 */
export default defineConfig({
  testDir: "./e2e",
  timeout: 60_000,
  expect: { timeout: 20_000 },
  fullyParallel: false, // tests share one API rate limit and one database
  workers: 1,
  reporter: [["list"]],
  use: {
    baseURL: process.env.E2E_BASE_URL ?? "http://localhost:3000",
    trace: "retain-on-failure",
    screenshot: "only-on-failure",
  },
  projects: [
    {
      name: "chromium",
      use: {
        ...devices["Desktop Chrome"],
        // Optional: use an already-installed Chromium instead of the one Playwright downloads.
        launchOptions: process.env.E2E_CHROMIUM_PATH ? { executablePath: process.env.E2E_CHROMIUM_PATH } : {},
      },
    },
  ],
});
