import { defineConfig } from '@playwright/test'

export default defineConfig({
  testDir: 'e2e',
  timeout: 120_000,
  expect: { timeout: 15_000 },
  workers: 1,
  use: {
    baseURL: process.env.AUREON_FRONTEND_URL || 'http://localhost:5173',
    trace: 'retain-on-failure',
  },
})
