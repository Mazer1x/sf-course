import { useState } from 'react'
import { useAuthStore } from '../store/auth'
import './AuthModal.css'

type Tab = 'login' | 'register' | 'forgot'

interface Props {
  onClose: () => void
  onSuccess?: () => void
}

const EyeIcon = ({ open }: { open: boolean }) =>
  open ? (
    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <path d="M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8z"/>
      <circle cx="12" cy="12" r="3"/>
    </svg>
  ) : (
    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <path d="M17.94 17.94A10.07 10.07 0 0 1 12 20c-7 0-11-8-11-8a18.45 18.45 0 0 1 5.06-5.94"/>
      <path d="M9.9 4.24A9.12 9.12 0 0 1 12 4c7 0 11 8 11 8a18.5 18.5 0 0 1-2.16 3.19"/>
      <line x1="1" y1="1" x2="23" y2="23"/>
    </svg>
  )

export function AuthModal({ onClose, onSuccess }: Props) {
  const [tab, setTab] = useState<Tab>('login')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [confirmPassword, setConfirmPassword] = useState('')
  const [showPassword, setShowPassword] = useState(false)
  const [localError, setLocalError] = useState<string | null>(null)

  const { login, register, forgotPassword, loading, error, forgotSuccess, clearError } = useAuthStore()

  const switchTab = (next: Tab) => {
    setTab(next)
    setLocalError(null)
    clearError()
  }

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    setLocalError(null)
    clearError()

    try {
      if (tab === 'login') {
        await login(email, password)
        onSuccess?.()
        onClose()
      } else if (tab === 'register') {
        if (password !== confirmPassword) { setLocalError('Пароли не совпадают'); return }
        if (password.length < 8) { setLocalError('Минимум 8 символов'); return }
        await register(email, password)
        onSuccess?.()
        onClose()
      } else {
        await forgotPassword(email)
        // stay on forgot tab to show success message
      }
    } catch {
      // error is set in store
    }
  }

  const displayError = localError ?? error

  return (
    <div className="auth-modal-overlay" onClick={onClose}>
      <div className="auth-modal" onClick={(e) => e.stopPropagation()}>
        <button className="auth-modal__close" onClick={onClose}>×</button>

        {tab !== 'forgot' && (
          <div className="auth-modal__tabs">
            <button
              className={`auth-modal__tab ${tab === 'login' ? 'active' : ''}`}
              onClick={() => switchTab('login')}
            >
              Вход
            </button>
            <button
              className={`auth-modal__tab ${tab === 'register' ? 'active' : ''}`}
              onClick={() => switchTab('register')}
            >
              Регистрация
            </button>
          </div>
        )}

        {tab === 'forgot' && forgotSuccess ? (
          <div className="auth-modal__forgot-success">
            <p className="auth-modal__forgot-success-title">Письмо отправлено</p>
            <p className="auth-modal__forgot-success-text">
              Проверьте почту — мы отправили ссылку для сброса пароля.
            </p>
            <button className="auth-modal__submit" onClick={() => switchTab('login')}>
              Вернуться ко входу
            </button>
          </div>
        ) : tab === 'forgot' ? (
          <form className="auth-modal__form" onSubmit={(e) => void handleSubmit(e)}>
            <p className="auth-modal__forgot-hint">
              Введите email — мы отправим ссылку для сброса пароля.
            </p>
            <input
              type="email"
              placeholder="Email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              required
              autoComplete="email"
              autoFocus
            />
            {displayError && <p className="auth-modal__error">{displayError}</p>}
            <button type="submit" className="auth-modal__submit" disabled={loading}>
              {loading ? 'Отправка...' : 'Отправить ссылку'}
            </button>
            <button type="button" className="auth-modal__forgot" onClick={() => switchTab('login')}>
              ← Назад ко входу
            </button>
          </form>
        ) : (
          <form className="auth-modal__form" onSubmit={(e) => void handleSubmit(e)}>
            <input
              type="email"
              placeholder="Email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              required
              autoComplete="email"
            />
            <div className="auth-modal__password-wrap">
              <input
                type={showPassword ? 'text' : 'password'}
                placeholder="Пароль"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                required
                autoComplete={tab === 'login' ? 'current-password' : 'new-password'}
              />
              <button
                type="button"
                className="auth-modal__eye"
                onClick={() => setShowPassword(v => !v)}
                tabIndex={-1}
              >
                <EyeIcon open={showPassword} />
              </button>
            </div>
            {tab === 'register' && (
              <div className="auth-modal__password-wrap">
                <input
                  type={showPassword ? 'text' : 'password'}
                  placeholder="Повторите пароль"
                  value={confirmPassword}
                  onChange={(e) => setConfirmPassword(e.target.value)}
                  required
                  autoComplete="new-password"
                />
              </div>
            )}

            {displayError && <p className="auth-modal__error">{displayError}</p>}

            <button type="submit" className="auth-modal__submit" disabled={loading}>
              {loading ? 'Загрузка...' : tab === 'login' ? 'Войти' : 'Создать аккаунт'}
            </button>

            {tab === 'login' && (
              <button type="button" className="auth-modal__forgot" onClick={() => switchTab('forgot')}>
                Забыли пароль?
              </button>
            )}
          </form>
        )}
      </div>
    </div>
  )
}
