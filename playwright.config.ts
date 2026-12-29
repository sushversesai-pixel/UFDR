import { defineConfig } from '@playwright/test';

const PORT = Number(process.env.UFDR_E2E_PORT || 8011);
const BASE_URL = `http://127.0.0.1:${PORT}`;

// Local runs use the installed Chrome when PW_CHANNEL=chrome (set below via env).
// CI installs Playwright chromium and leaves PW_CHANNEL empty.
export default defineConfig({
  testDir: './e2e',
  timeout: 120_000,
  expect: { timeout: 15_000 },
  fullyParallel: false,
  workers: 1,
  retries: 0,
  reporter: [['list']],
  use: {
    baseURL: BASE_URL,
    headless: true,
    viewport: { width: 1440, height: 900 },
    channel: process.env.PW_CHANNEL || undefined,
    screenshot: 'only-on-failure',
    trace: 'retain-on-failure',
  },
  webServer: {
    command: 'python e2e_server.py',
    cwd: './backend',
    url: `${BASE_URL}/health`,
    reuseExistingServer: false,
    timeout: 240_000,
    env: {
      UFDR_E2E_PORT: String(PORT),
      UFDR_LIGHTWEIGHT_MODE: 'true',
    },
  },
});
