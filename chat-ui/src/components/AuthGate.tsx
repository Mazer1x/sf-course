import { useState } from 'react'
import { AuthModal } from './AuthModal'
import { useAuthStore } from '../store/auth'
import './AuthGate.css'

interface Props {
  onAuthSuccess?: () => void
}

export function AuthGate({ onAuthSuccess }: Props) {
  const [showModal, setShowModal] = useState(false)
  const { isAuthenticated } = useAuthStore()

  if (isAuthenticated) return null

  return (
    <div className="auth-gate">
      <div className="auth-gate__icon">🔒</div>
      <h3 className="auth-gate__title">Войдите, чтобы продолжить</h3>
      <p className="auth-gate__text">
        Для генерации сайта нужно создать аккаунт. Это бесплатно и займёт минуту.
      </p>
      <button
        className="auth-gate__btn"
        onClick={() => setShowModal(true)}
      >
        Войти / Зарегистрироваться
      </button>

      {showModal && (
        <AuthModal
          onClose={() => setShowModal(false)}
          onSuccess={onAuthSuccess}
        />
      )}
    </div>
  )
}
