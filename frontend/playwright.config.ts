import { defineConfig, devices } from '@playwright/test';

export default defineConfig({
  testDir: './e2e',
  timeout: 30_000,
  fullyParallel: false,
  workers: 1,
  reporter: [['list'], ['html', { outputFolder: 'playwright-report', open: 'never' }]],
  use: { baseURL: 'http://127.0.0.1:5175', browserName: 'chromium', headless: true, screenshot: 'only-on-failure', trace: 'retain-on-failure' },
  webServer: [
    { command: 'cd ../backend && EWS_E2E_DB=/tmp/ews_phase5i.db ../.venv/bin/python ../frontend/e2e/setup.py && EWS_E2E_DB=/tmp/ews_phase5i.db DATABASE_URL=sqlite:////tmp/ews_phase5i.db ALLOWED_ORIGINS=http://127.0.0.1:5175 ../.venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port 8011', url: 'http://127.0.0.1:8011/api/health', reuseExistingServer: false, timeout: 30_000 },
    { command: 'VITE_API_TARGET=http://127.0.0.1:8011 npm run dev -- --host 127.0.0.1 --port 5175', url: 'http://127.0.0.1:5175', reuseExistingServer: false, timeout: 30_000 },
  ],
});
