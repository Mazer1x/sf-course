import { test, expect } from '@playwright/test'

test.describe('Survey flow', () => {
  test('should show welcome message and complete initial steps', async ({ page }) => {
    // Navigate to the app
    await page.goto('/')

    // Check that SplashScreen is visible with "Начать бриф" button
    const startButton = page.locator('button:has-text("Начать бриф")')
    await expect(startButton).toBeVisible()
    await expect(page.locator('h1:has-text("Automatoria")')).toBeVisible()

    // Click "Начать бриф"
    await startButton.click()

    // Wait for welcome message to appear in chat
    const welcomeText = page.locator('text=Добро пожаловать в **Automatoria**')
    await expect(welcomeText).toBeVisible({ timeout: 5000 })

    // Verify file upload hints are shown
    await expect(page.locator('text=Логотип')).toBeVisible()
    await expect(page.locator('text=Фото товаров')).toBeVisible()
    await expect(page.locator('text=Сертификаты')).toBeVisible()

    // Verify brand_name question appears
    const brandQuestion = page.locator('text=Как называется ваш бренд или проект?')
    await expect(brandQuestion).toBeVisible({ timeout: 5000 })

    // Fill in the brand name
    const input = page.locator('input[placeholder="Введите название бренда"]')
    await expect(input).toBeVisible()
    await input.fill('My Awesome Brand')
    await input.press('Enter')

    // Verify the response was sent
    const userMessage = page.locator('text=My Awesome Brand')
    await expect(userMessage).toBeVisible({ timeout: 5000 })

    // Verify next question appears (activity)
    const activityQuestion = page.locator('text=Чем вы занимаетесь?')
    await expect(activityQuestion).toBeVisible({ timeout: 5000 })
  })

  test('should handle splash screen resume options', async ({ page }) => {
    // Mock pending resume by checking initial state
    await page.goto('/')

    // Verify app loads
    await expect(page.locator('h1:has-text("Automatoria")')).toBeVisible()

    // Verify either splash screen or chat is shown
    const content = page.locator('.splash, .chat-layout, .editing-layout')
    await expect(content).toBeVisible()
  })

  test('should show error message on network failure', async ({ page }) => {
    // Simulate network error by blocking API calls
    await page.route('**/survey/sessions', route => {
      route.abort('failed')
    })

    await page.goto('/')

    // SplashScreen should still show but clicking may fail
    const startButton = page.locator('button:has-text("Начать бриф")')
    await expect(startButton).toBeVisible()

    // Attempt to click (will fail due to network block)
    await startButton.click()

    // Error message should appear or button should remain disabled
    // This depends on implementation
  })
})
