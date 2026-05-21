# E2E Тесты для Automatoria Chat UI

## Установка

E2E тесты используют Playwright. Зависимости уже установлены через `npm install`.

## Запуск тестов

### Требования перед запуском
1. Убедитесь что dev-сервер запущен: `npm run dev` (в отдельном терминале)
2. Или позвольте Playwright запустить его автоматически

### Команды

```bash
# Запустить все e2e тесты
npm run e2e

# Запустить тесты в режиме отладки
npm run e2e:debug

# Запустить с UI (рекомендуется для разработки)
npm run e2e:ui

# Запустить конкретный файл тестов
npm run e2e -- e2e/survey.spec.ts

# Запустить с определённым браузером
npm run e2e -- --project=chromium
```

## Написанные тесты

### `e2e/survey.spec.ts`

#### 1. "should show welcome message and complete initial steps"
Проверяет полный flow от SplashScreen до первого шага:
- SplashScreen видна с кнопкой "Начать бриф"
- После клика на кнопку появляется welcome-сообщение с приветствием
- Welcome содержит список загружаемых файлов (логотип, фото товаров, сертификаты и т.д.)
- После welcome появляется вопрос о названии бренда
- Пользователь может заполнить ответ и отправить
- Следующий вопрос (activity) загружается корректно

#### 2. "should handle splash screen resume options"
Проверяет начальное состояние приложения:
- Приложение загружается
- SplashScreen или chat видны

#### 3. "should show error message on network failure"
Проверяет обработку ошибок сети:
- При сбое соединения приложение остаётся функциональным

## Конфигурация

`playwright.config.ts`:
- **Браузеры**: Chromium (Firefox и WebKit можно добавить)
- **Base URL**: http://localhost:5173
- **Timeout**: 180 сек на запуск webServer
- **Отчёты**: HTML report в директории test-results/

## Результаты

После запуска тестов откройте отчёт:
```bash
npx playwright show-report
```

## Кастомизация

### Добавить новый тест
Отредактируйте `e2e/survey.spec.ts`:

```typescript
test('should skip products when clicking No', async ({ page }) => {
  await page.goto('/')
  const startButton = page.locator('button:has-text("Начать бриф")')
  await startButton.click()
  
  // Дождитесь шага product_choice
  const skipButton = page.locator('button:has-text("Нет")')
  await skipButton.click()
  
  // Проверьте что перешли в usp
  const uspText = page.locator('text=Главное преимущество')
  await expect(uspText).toBeVisible()
})
```

### Отключить webServer (для кастомной конфигурации)
В `playwright.config.ts` закомментируйте секцию `webServer`:
```typescript
// webServer: { ... }
```

Затем запустите dev-сервер отдельно:
```bash
npm run dev &
sleep 3
npm run e2e
```

## Трубшутинг

### Ошибка: "Timed out waiting from config.webServer"
- Dev-сервер не стартует достаточно быстро
- **Решение**: Увеличьте `timeout` в `playwright.config.ts` или запустите dev-сервер отдельно

### Ошибка: "net::ERR_CONNECTION_REFUSED"
- Dev-сервер не запущен
- **Решение**: `npm run dev` в отдельном терминале, затем `npm run e2e`

### Тесты медленные
- Используйте параллельное выполнение: `workers` в config
- Или запустите конкретный тест: `npm run e2e -- e2e/survey.spec.ts:4`

## CI/CD

Для GitHub Actions добавьте в `.github/workflows/test.yml`:

```yaml
- name: Run E2E tests
  run: |
    npm install --prefix chat-ui
    npm run e2e --prefix chat-ui
```
