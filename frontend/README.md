# AgentQA Cloud: frontend

Next.js 16 (App Router), TypeScript, Tailwind v4. See the repository root `README.md` for setup, tests and architecture.

```bash
npm install
npm run dev          # http://localhost:3000, expects the API at NEXT_PUBLIC_API_URL
npm run lint
npm run typecheck    # generates Next.js route types, then runs tsc
npm run build
npm run test:e2e     # Playwright, needs a running backend and `next start`
```

Note: this Next.js version has breaking changes from older releases. `AGENTS.md` points to the bundled docs in `node_modules/next/dist/docs/`.
