import { test, expect } from '@playwright/test'

test.describe('auth flow', () => {
  test('signup → redirects to /', async ({ page }) => {
    await page.goto('/signup')
    await page.getByLabel('Organisation name').fill('E2E Corp')
    await page.getByLabel('Email').fill(`e2e+${Date.now()}@example.com`)
    await page.getByLabel('Password').fill('password12345')
    await page.getByRole('button', { name: /create account/i }).click()
    await expect(page).toHaveURL('/')
  })

  test('login → redirects to /', async ({ page }) => {
    await page.goto('/login')
    await page.getByLabel('Email').fill('demo@example.com')
    await page.getByLabel('Password').fill('password')
    await page.getByRole('button', { name: /sign in/i }).click()
    await expect(page).toHaveURL('/')
  })

  test('unauthenticated visit to / redirects to /login', async ({ page }) => {
    await page.context().clearCookies()
    await page.evaluate(() => localStorage.clear())
    await page.goto('/')
    await expect(page).toHaveURL('/login')
  })
})
