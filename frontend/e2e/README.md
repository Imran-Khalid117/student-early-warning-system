# Phase 5I E2E

From the project root:

```bash
cd frontend
npm install
npx playwright install chromium   # once, if Chromium is unavailable
npm run test:e2e
```

Use `npm run test:e2e:headed` for a visible browser. The configured servers use a temporary `/tmp/ews_phase5i.db`; credentials can be supplied with `E2E_ADMIN_USER` and `E2E_ADMIN_PASSWORD`. Failure screenshots/traces are retained by Playwright.
