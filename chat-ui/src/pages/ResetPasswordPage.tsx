import { useState } from 'react'
import { useAuthStore } from '../store/auth'
import './ResetPasswordPage.css'

interface Props {
  token: string
}

export function ResetPasswordPage({ token }: Props) {
  const [password, setPassword] = useState('')
  const [confirmPassword, setConfirmPassword] = useState('')
  const [localError, setLocalError] = useState<string | null>(null)

  const { resetPassword, loading, error, resetSuccess, clearError, clearResetSuccess } =
    useAuthStore()

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    setLocalError(null)
    clearError()

    if (password !== confirmPassword) {
      setLocalError('Пароли не совпадают')
      return
    }

    if (password.length < 8) {
      setLocalError('Пароль должен содержать минимум 8 символов')
      return
    }

    if (!token) {
      setLocalError('Токен сброса пароля не найден. Запросите новую ссылку.')
      return
    }

    try {
      await resetPassword(token, password)
    } catch {
      // error is set in store
    }
  }

  const displayError = localError ?? error

  if (resetSuccess) {
    return (
      <div className="reset-page">
        <div className="reset-card">
          <div className="reset-card__success">
            <h2 className="reset-card__success-title">Пароль изменён</h2>
            <p className="reset-card__success-text">
              Вы можете войти с новым паролем.
            </p>
            <a
              href="/"
              className="reset-card__back-link"
              onClick={() => clearResetSuccess()}
            >
              На главную
            </a>
          </div>
        </div>
      </div>
    )
  }

  return (
    <div className="reset-page">
      <div className="reset-card">
        <h2 className="reset-card__title">Сброс пароля</h2>
        <p className="reset-card__subtitle">Введите новый пароль для вашего аккаунта</p>

        <form className="reset-card__form" onSubmit={(e) => void handleSubmit(e)}>
          <input
            type="password"
            placeholder="Новый пароль"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            required
            autoComplete="new-password"
            minLength={8}
          />
          <input
            type="password"
            placeholder="Повторите пароль"
            value={confirmPassword}
            onChange={(e) => setConfirmPassword(e.target.value)}
            required
            autoComplete="new-password"
          />

          {displayError && (
            <p className="reset-card__error">{displayError}</p>
          )}

          <button
            type="submit"
            className="reset-card__submit"
            disabled={loading}
          >
            {loading ? 'Сохранение...' : 'Сохранить пароль'}
          </button>
        </form>

        <a href="/" className="reset-card__back-link">
          Вернуться на главную
        </a>
      </div>
    </div>
  )
}
