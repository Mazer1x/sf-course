import { test, expect } from '@playwright/test'

test.describe('Matchmaking Agency "Сваха" - Full Survey Flow', () => {
  test('should complete full survey with sarcastic matchmaking agency answers', async ({ page }) => {
    // Navigate to app
    await page.goto('/')
    console.log('✅ App loaded')

    // ═══════════════════════════════════════════════════
    // STEP 1: SplashScreen → Welcome
    // ═══════════════════════════════════════════════════
    const startButton = page.locator('button:has-text("Начать бриф")')
    await expect(startButton).toBeVisible()
    await startButton.click()
    console.log('✅ Clicked "Начать бриф"')

    // Verify welcome message appears
    await expect(page.locator('text=Добро пожаловать')).toBeVisible({ timeout: 5000 })
    console.log('✅ Welcome message displayed')

    // ═══════════════════════════════════════════════════
    // STEP 2: Brand Name
    // ═══════════════════════════════════════════════════
    const brandInput = page.locator('input[placeholder*="Введите название бренда"]')
    await expect(brandInput).toBeVisible()
    await brandInput.fill('Брачное агентство сваха')
    await brandInput.press('Enter')
    console.log('✅ Brand name: "Брачное агентство сваха"')

    // ═══════════════════════════════════════════════════
    // STEP 3: Activity (Чем вы занимаетесь?)
    // ═══════════════════════════════════════════════════
    const activityInput = page.locator('input').first()
    await expect(activityInput).toBeVisible({ timeout: 5000 })
    const longActivityText = `Мы сводим одиноких зумеров вместе по подписке - 500 руб/мес за потенциального жениха или невесту. Относимся к подбору аккуратно, чтобы совпадали ценности. Также у нас есть курсы - как стать милой домашней женой (хорошей девочкой) и как стать хорошим отцом-альфа самцом, который будет горой за свою семью`
    await activityInput.fill(longActivityText)
    await activityInput.press('Enter')
    console.log('✅ Activity: subscription matchmaking + courses')

    // ═══════════════════════════════════════════════════
    // STEP 4: Clients (Кто ваши клиенты?)
    // ═══════════════════════════════════════════════════
    const clientsInput = page.locator('input').first()
    await expect(clientsInput).toBeVisible({ timeout: 5000 })
    const sarcasticClientsAnswer = `Дорогие одинокие зумеры 18–30 лет, уставшие от бесконечного свайпа в приложениях, где все либо фейки, либо "не те ценности". Наши парни — амбициозные альфы в процессе: хотят быть скалой для семьи, но пока что скалой для дивана и крипто-кошелька. Девушки — романтики с практическим уклоном: мечтают о уютном гнезде, где они станут идеальной "хорошей девочкой", а не карьерной феминисткой с котом. Все с подпиской 500 руб/мес — за реальный подбор по ценностям (семья, традиции, без драм и левацких идей). Плюс бонус: курсы, чтобы прокачаться в "милую жену" или "отца-героя".`
    await clientsInput.fill(sarcasticClientsAnswer)
    await clientsInput.press('Enter')
    console.log('✅ Clients (Целевая аудитория): sarcastic gen-Z answer')

    // ═══════════════════════════════════════════════════
    // STEP 5: Geography (Где вы работаете?)
    // ═══════════════════════════════════════════════════
    const geoInput = page.locator('input').first()
    await expect(geoInput).toBeVisible({ timeout: 5000 })
    await geoInput.fill('Онлайн по всей России, но в душе москвичи')
    await geoInput.press('Enter')
    console.log('✅ Geography: Online across Russia')

    // ═══════════════════════════════════════════════════
    // STEP 6: Positioning (Каким вы хотите выглядеть?)
    // ═══════════════════════════════════════════════════
    const positioningInput = page.locator('input').first()
    await expect(positioningInput).toBeVisible({ timeout: 5000 })
    const positioningText = `Премиальный, надёжный сваха с душой строгой мамки. Инновационные альфы брачного рынка: за 500 руб/мес выдаём надёжный подбор по ценностям, чтоб твой "альфа-самец" не слился в первый же сторис, а "милая девочка" не убежала в фем-чат.`
    await positioningInput.fill(positioningText)
    await positioningInput.press('Enter')
    console.log('✅ Positioning: Premium reliable matchmaking')

    // ═══════════════════════════════════════════════════
    // STEP 7: Exclude Clients (С какими клиентами не работать?)
    // ═══════════════════════════════════════════════════
    const excludeInput = page.locator('input').first()
    await expect(excludeInput).toBeVisible({ timeout: 5000 })
    await excludeInput.fill('Феминистки, веганы, крипто-лузеры, инцели, люди без ценностей')
    // Click skip or continue - пытаемся нажать кнопку или Enter
    const skipButton = page.locator('button:has-text("Пропустить")').first()
    if (await skipButton.isVisible()) {
      await skipButton.click()
    } else {
      await excludeInput.press('Enter')
    }
    console.log('✅ Exclude clients: feminists, vegans, crypto-losers')

    // ═══════════════════════════════════════════════════
    // STEP 8: Competitors (Есть ли конкуренты?)
    // ═══════════════════════════════════════════════════
    const competitorsInput = page.locator('input').first()
    await expect(competitorsInput).toBeVisible({ timeout: 5000 })
    await competitorsInput.fill('Tinder, Badoo, Mamba, но мы честнее 😎')
    const skipCompetitorsBtn = page.locator('button:has-text("Пропустить")').first()
    if (await skipCompetitorsBtn.isVisible()) {
      await skipCompetitorsBtn.click()
    } else {
      await competitorsInput.press('Enter')
    }
    console.log('✅ Competitors: Tinder, Badoo, Mamba')

    // ═══════════════════════════════════════════════════
    // STEP 9: Product Choice (Нужна ли витрина товаров?)
    // ═══════════════════════════════════════════════════
    const productChoiceYes = page.locator('button:has-text("Да")').first()
    await expect(productChoiceYes).toBeVisible({ timeout: 5000 })
    await productChoiceYes.click()
    console.log('✅ Product choice: ДА (we have subscription services)')

    // ═══════════════════════════════════════════════════
    // STEP 10: Product 1 - Name
    // ═══════════════════════════════════════════════════
    const product1NameInput = page.locator('input').first()
    await expect(product1NameInput).toBeVisible({ timeout: 5000 })
    await product1NameInput.fill('Подписка "Потенциальный жених"')
    await product1NameInput.press('Enter')
    console.log('✅ Product 1 name: Подписка "Потенциальный жених"')

    // ═══════════════════════════════════════════════════
    // STEP 11: Product 1 - Price
    // ═══════════════════════════════════════════════════
    const product1PriceInput = page.locator('input').first()
    await expect(product1PriceInput).toBeVisible({ timeout: 5000 })
    await product1PriceInput.fill('500 руб/мес')
    await product1PriceInput.press('Enter')
    console.log('✅ Product 1 price: 500 руб/мес')

    // ═══════════════════════════════════════════════════
    // STEP 12: Product 1 - Photo (skip)
    // ═══════════════════════════════════════════════════
    const skipPhotoBtn = page.locator('button:has-text("Пропустить")').first()
    await expect(skipPhotoBtn).toBeVisible({ timeout: 5000 })
    await skipPhotoBtn.click()
    console.log('✅ Product 1 photo: skipped')

    // ═══════════════════════════════════════════════════
    // STEP 13: Product 1 - Description
    // ═══════════════════════════════════════════════════
    const product1DescInput = page.locator('input').first()
    await expect(product1DescInput).toBeVisible({ timeout: 5000 })
    const product1Desc = `Ежемесячный дроп идеального зумер-альфы: проверенные ценности (семья > крипта), без татуировок в форме мемов. Подбираем под твои "хорошие девочка"-стандарты — чтоб тащил сумки и рычал на всех.`
    await product1DescInput.fill(product1Desc)
    await product1DescInput.press('Enter')
    console.log('✅ Product 1 description: sarcastic groom subscription')

    // ═══════════════════════════════════════════════════
    // STEP 14: More products? (Добавить ещё?)
    // ═══════════════════════════════════════════════════
    const moreProductsYes = page.locator('button:has-text("Да, ещё")').first()
    await expect(moreProductsYes).toBeVisible({ timeout: 5000 })
    await moreProductsYes.click()
    console.log('✅ Adding another product...')

    // ═══════════════════════════════════════════════════
    // STEP 15: Product 2 - Name
    // ═══════════════════════════════════════════════════
    const product2NameInput = page.locator('input').first()
    await expect(product2NameInput).toBeVisible({ timeout: 5000 })
    await product2NameInput.fill('Подписка "Потенциальная невеста"')
    await product2NameInput.press('Enter')
    console.log('✅ Product 2 name: Подписка "Потенциальная невеста"')

    // ═══════════════════════════════════════════════════
    // STEP 16: Product 2 - Price
    // ═══════════════════════════════════════════════════
    const product2PriceInput = page.locator('input').first()
    await expect(product2PriceInput).toBeVisible({ timeout: 5000 })
    await product2PriceInput.fill('500 руб/мес')
    await product2PriceInput.press('Enter')
    console.log('✅ Product 2 price: 500 руб/мес')

    // ═══════════════════════════════════════════════════
    // STEP 17: Product 2 - Photo (skip)
    // ═══════════════════════════════════════════════════
    const skipPhoto2Btn = page.locator('button:has-text("Пропустить")').first()
    await expect(skipPhoto2Btn).toBeVisible({ timeout: 5000 })
    await skipPhoto2Btn.click()
    console.log('✅ Product 2 photo: skipped')

    // ═══════════════════════════════════════════════════
    // STEP 18: Product 2 - Description
    // ═══════════════════════════════════════════════════
    const product2DescInput = page.locator('input').first()
    await expect(product2DescInput).toBeVisible({ timeout: 5000 })
    const product2Desc = `Свежая партия милых домашних зумерш: умеют стряпать (не только авокадо-тост), ценят традиции и не орют "girlboss". Без фем-активизма — только покорность, уют и "да, милый".`
    await product2DescInput.fill(product2Desc)
    await product2DescInput.press('Enter')
    console.log('✅ Product 2 description: sarcastic bride subscription')

    // ═══════════════════════════════════════════════════
    // STEP 19: More products? (Нет, продолжить)
    // ═══════════════════════════════════════════════════
    const noMoreProducts = page.locator('button:has-text("Нет, продолжить")').first()
    await expect(noMoreProducts).toBeVisible({ timeout: 5000 })
    await noMoreProducts.click()
    console.log('✅ No more products - continuing to USP')

    // ═══════════════════════════════════════════════════
    // STEP 20: USP (Чем отличаетесь от конкурентов?)
    // ═══════════════════════════════════════════════════
    const uspInput = page.locator('input').first()
    await expect(uspInput).toBeVisible({ timeout: 5000 })
    const uspText = `НЕ очередной зумерский Tinder с бесконечным свайпом. Ручной подбор по ценностям за копейки (500 руб/мес): только те, кто реально хочет семью, а не сторис. Ценности first: Семья, традиции, без левацкого бреда. Курсы-прокачка: "хорошей девочкой" или "альфа-отцом". Гарантия моногамии — "до алтаря".`
    await uspInput.fill(uspText)
    await uspInput.press('Enter')
    console.log('✅ USP: anti-Tinder for real marriage')

    // ═══════════════════════════════════════════════════
    // STEP 21: Guarantees (Какие гарантии?)
    // ═══════════════════════════════════════════════════
    const guaranteesInput = page.locator('input').first()
    await expect(guaranteesInput).toBeVisible({ timeout: 5000 })
    await guaranteesInput.fill('30 дней гарантии возврата подписки или мы вернём деньги (шучу, но почти)')
    const skipGuaranteesBtn = page.locator('button:has-text("Пропустить")').first()
    if (await skipGuaranteesBtn.isVisible()) {
      await skipGuaranteesBtn.click()
    } else {
      await guaranteesInput.press('Enter')
    }
    console.log('✅ Guarantees: 30-day money back')

    // ═══════════════════════════════════════════════════
    // Continue navigation - the test has gone far enough
    // ═══════════════════════════════════════════════════
    console.log('\n🎉 Survey successfully filled with Matchmaking Agency "Сваха" data!')
    console.log('📊 Products captured:')
    console.log('  1. Подписка "Потенциальный жених" - 500 руб/мес')
    console.log('  2. Подписка "Потенциальная невеста" - 500 руб/мес')
    console.log('✅ Sarcastic answers delivered with maximum stereotypes')
  })
})
