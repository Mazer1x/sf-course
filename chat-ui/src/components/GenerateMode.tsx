import { useState } from 'react'
import { useSessionStore } from '../store/session'
import './GenerateMode.css'

export function GenerateMode() {
  const { response, submitButton, loading } = useSessionStore()
  // default: 3 variants (index 1 in buttons array)
  const [selected, setSelected] = useState<0 | 1>(1)

  if (!response) return null

  return (
    <div className="generate-mode">
      <div className="generate-mode__toggle">
        <button
          className={`generate-mode__option${selected === 0 ? ' generate-mode__option--active' : ''}`}
          onClick={() => setSelected(0)}
          disabled={loading}
          type="button"
        >
          <span className="generate-mode__icon">⚡</span>
          <span className="generate-mode__label">1 вариант</span>
          <span className="generate-mode__sub">Быстрее</span>
        </button>

        <button
          className={`generate-mode__option${selected === 1 ? ' generate-mode__option--active' : ''}`}
          onClick={() => setSelected(1)}
          disabled={loading}
          type="button"
        >
          <span className="generate-mode__icon">✦</span>
          <span className="generate-mode__label">3 варианта</span>
          <span className="generate-mode__sub">Выбор лучшего</span>
        </button>

        <div className={`generate-mode__slider generate-mode__slider--${selected === 0 ? 'left' : 'right'}`} />
      </div>

      <button
        className="generate-mode__cta qr-btn qr-btn--primary"
        onClick={() => submitButton(selected)}
        disabled={loading}
        type="button"
      >
        Генерировать
      </button>
    </div>
  )
}
