import { defineConfig, devices } from '@playwright/test';

const python = process.env.PYTHON || 'python';
const baseURL = process.env.WORKSPACE_URL || 'http://127.0.0.1:4173';
const executablePath = process.env.CHROMIUM_EXECUTABLE;

export default defineConfig({
  testDir: './tests/browser',
  timeout: 35_000,
  workers: 2,
  reporter: 'list',
  use: {baseURL, trace:'retain-on-failure'},
  webServer: process.env.WORKSPACE_URL ? undefined : {
    command:`"${python}" scripts/serve_workspace.py`,
    url:baseURL,
    reuseExistingServer:!process.env.CI,
    timeout:20_000,
  },
  projects: [
    {name:'chromium',use:{...devices['Desktop Chrome'],launchOptions:executablePath ? {executablePath} : {}}},
    {name:'firefox',use:{...devices['Desktop Firefox']}},
    {name:'webkit',use:{...devices['Desktop Safari']}},
  ],
});
