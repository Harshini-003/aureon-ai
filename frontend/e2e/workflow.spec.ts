import { mkdir } from 'node:fs/promises'
import { expect, test } from '@playwright/test'

test('author uploads evidence and a separate reviewer downloads the approved PDF', async ({
  page,
  browser,
  baseURL,
}) => {
  const suffix = Date.now()
  const reviewer = await browser.newPage({ baseURL })
  for (const [tab, name, email] of [
    [page, 'Synthetic Analyst', 'analyst-' + suffix + '@example.com'],
    [reviewer, 'Synthetic Reviewer', 'reviewer-' + suffix + '@example.com'],
  ] as const) {
    await tab.goto('/register')
    await tab.getByLabel('Full name').fill(name)
    await tab.getByLabel('Email').fill(email)
    await tab.getByLabel('Password').fill('synthetic-test-password')
    await tab.getByRole('button', { name: 'Create account' }).click()
    await expect(tab.getByRole('heading', { name: 'Create a workspace' })).toBeVisible()
  }
  await page.getByLabel('Workspace name').fill('Synthetic operations')
  await page.getByRole('button', { name: 'Create workspace' }).click()
  await page.getByRole('link', { name: 'Workspace settings' }).click()
  await page.getByLabel('Email').fill('reviewer-' + suffix + '@example.com')
  await page.getByRole('button', { name: 'Add member' }).click()
  await expect(page.getByText('Member added.')).toBeVisible()
  await page.getByRole('link', { name: 'Documents', exact: true }).click()
  await page.getByLabel('Choose files or drop them here').setInputFiles({
    name: 'supplier-risk.txt',
    mimeType: 'text/plain',
    buffer: Buffer.from('Supplier risk: a single supplier provides 62% of power modules.'),
  })
  await page.getByRole('button', { name: 'Upload documents' }).click()
  await expect(page.getByText('ready', { exact: true })).toBeVisible({ timeout: 45_000 })
  await page.getByRole('link', { name: 'Knowledge Base' }).click()
  await page.getByLabel('Search documents').fill('supplier risk')
  await page.getByRole('button', { name: 'Search' }).click()
  await expect(page.getByText('supplier-risk.txt · Document text')).toBeVisible()
  await expect(page.locator('mark').filter({ hasText: 'Supplier' })).toHaveCount(2)
  await page.getByRole('link', { name: 'Workflow Studio' }).click()
  await page.getByLabel('Analysis request').fill('Identify the supplier risk.')
  await page.getByRole('button', { name: 'Start analysis' }).click()
  await page.getByRole('link', { name: /Identify the supplier risk/ }).click()
  await expect(page.getByText('6 of 6 stages completed')).toBeVisible({ timeout: 45_000 })
  await expect(
    page.getByRole('list', { name: 'Execution timeline' }).getByText('completed'),
  ).toHaveCount(6)
  await expect(page.getByRole('button', { name: 'Approve report' })).toHaveCount(0)
  await expect(page.getByText(/supplier-risk.txt · Document text · Excerpt/)).toBeVisible()
  await reviewer.reload()
  await reviewer.getByRole('link', { name: 'Approvals' }).click()
  await reviewer.getByRole('link', { name: /Identify the supplier risk/ }).click()
  await reviewer.getByLabel('Review note').fill('Focus on the concentration of power module supply.')
  await reviewer.getByRole('button', { name: 'Request revision' }).click()
  await expect(reviewer.getByRole('heading', { name: 'Review record' })).toBeVisible()
  await page.getByLabel('Revised analysis objective').fill('Assess supplier concentration risk.')
  await page.getByRole('button', { name: 'Submit revision' }).click()
  await expect(page.getByRole('link', { name: /View previous assessment/ })).toBeVisible()
  await reviewer.getByRole('link', { name: 'Approvals' }).click()
  await reviewer
    .getByRole('link', { name: /Assess supplier concentration risk/ })
    .click({ timeout: 45_000 })
  await reviewer.getByRole('button', { name: 'Approve report' }).click()
  await reviewer.getByRole('link', { name: 'Reports', exact: true }).click()
  await reviewer.getByRole('link', { name: /Assess supplier concentration risk/ }).click()
  await reviewer.getByRole('button', { name: 'Preview PDF' }).click()
  await expect(reviewer.getByTitle('Approved report PDF')).toBeVisible()
  const download = reviewer.waitForEvent('download')
  await reviewer.getByRole('button', { name: 'Download PDF' }).click()
  expect((await download).suggestedFilename()).toMatch(/^aureon-report-\d+\.pdf$/)
  await reviewer.getByRole('link', { name: 'Audit activity' }).click()
  await expect(reviewer.getByText('report downloaded')).toBeVisible()
  await reviewer.setViewportSize({ width: 1440, height: 960 })
  await reviewer.getByRole('link', { name: 'Overview' }).click()
  await expect(reviewer.locator('.metric').filter({ hasText: 'Approved reports' })).toContainText('1')
  await mkdir('../docs/screenshots', { recursive: true })
  await reviewer.screenshot({ path: '../docs/screenshots/dashboard-1440.png' })
  await page.getByRole('link', { name: 'Workspace settings' }).click()
  await page.getByLabel('New workspace name').fill('Second audit workspace')
  await page.getByRole('button', { name: 'Create workspace' }).click()
  await expect(page.getByLabel('Current workspace').locator('option:checked')).toHaveText(
    'Second audit workspace',
  )
  await page.getByLabel('Current workspace').selectOption({ label: 'Synthetic operations' })
  await page.reload()
  await expect(page.getByLabel('Current workspace').locator('option:checked')).toHaveText(
    'Synthetic operations',
  )
  await reviewer.close()
})
