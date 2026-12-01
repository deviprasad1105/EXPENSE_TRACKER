import { defineConfig } from '@playwright/test'

// Where and as whom the tests run come from the environment (never commit passwords):
//   E2E_BASE_URL (default http://localhost:4321), E2E_USER / E2E_PASSWORD, E2E_ADMIN_USER / E2E_ADMIN_PASSWORD
// E2E_CHANNEL picks the browser (default: the installed Google Chrome; `msedge`, or empty for Playwright's own Chromium).
export default defineConfig({
  testDir: './tests',
  globalSetup: './tests/global-setup.js',
  timeout: 60_000,
  retries: process.env.CI ? 1 : 0,
  reporter: [['list'], ['html', { open: 'never' }]],
  use: {
    baseURL: process.env.E2E_BASE_URL || 'http://localhost:4321',
    channel: process.env.E2E_CHANNEL ?? 'chrome',
    viewport: { width: 1440, height: 1000 },
    screenshot: 'only-on-failure',
    trace: 'retain-on-failure',
  },
})
