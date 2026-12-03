import { mkdir } from 'node:fs/promises'
import { expect, test } from '@playwright/test'

test('landing and workspace fit desktop and mobile viewports', async ({ page }) => {
  await mkdir('../docs/screenshots', { recursive: true })
  await page.emulateMedia({ reducedMotion: 'reduce' })
  for (const width of [1440, 1280, 390]) {
    await page.setViewportSize({ width, height: width === 390 ? 844 : 960 })
    await page.goto('/')
    await expect(page.getByRole('heading', { name: 'Intelligence beyond boundaries.' })).toBeVisible()
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width)
    await page.screenshot({ path: '../docs/screenshots/landing-' + width + '.png' })
  }
  await page.setViewportSize({ width: 1440, height: 960 })
  await page.goto('/register')
  await page.getByLabel('Full name').fill('Portfolio Analyst')
  await page.getByLabel('Email').fill('visual-' + Date.now() + '@example.com')
  await page.getByLabel('Password').fill('synthetic-test-password')
  await page.getByRole('button', { name: 'Create account' }).click()
  await page.getByLabel('Workspace name').fill('Northbridge Operations')
  await page.getByRole('button', { name: 'Create workspace' }).click()
  await expect(page.getByRole('heading', { name: 'Welcome, Portfolio' })).toBeVisible()
  await expect(page.getByRole('status')).toHaveCount(0)
  await page.getByRole('button', { name: 'Switch color theme' }).click()
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'light')
  await page.setViewportSize({ width: 390, height: 844 })
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(390)
  await page.screenshot({ path: '../docs/screenshots/dashboard-390-light.png' })
  await page.getByRole('button', { name: 'Toggle navigation' }).click()
  await expect(page.getByRole('navigation', { name: 'Workspace' })).toBeVisible()
})
