import { memo } from 'react'
import { ThemeToggle } from './ThemeToggle'
import './Sidebar.css'

const STAGE_LABELS: Record<string, string> = {
  strategy: 'Стратегия',
  design: 'Дизайн',
  domain: 'Домен',
  generate: 'Генерация',
  payment: 'Оплата',
  deploy: 'Запуск',
}

interface Props {
  stage: string
  progress: number
  isAuthenticated?: boolean
  onCabinet?: () => void
  onLogin?: () => void
}

export const Sidebar = memo(function Sidebar({ stage, progress, isAuthenticated, onCabinet, onLogin }: Props) {
  return (
    <aside className="sidebar" role="complementary">
      <div className="sidebar__inner">
        {/* Brand */}
        <div className="sidebar__brand">
          <img
            src={`${import.meta.env.BASE_URL}logo.png`}
            alt="Automatoria"
            className="sidebar__logo"
          />
          <span className="sidebar__name">Automatoria</span>
        </div>

        {/* Gradient divider */}
        <div className="sidebar__divider" />

        {/* Progress */}
        <div className="sidebar__progress">
          <div className="sidebar__stage-row">
            <span className="sidebar__stage">
              {STAGE_LABELS[stage] ?? stage}
            </span>
            <span className="sidebar__pct">{progress}%</span>
          </div>
          <div className="sidebar__bar">
            <div
              className="sidebar__bar-fill"
              style={{ width: `${progress}%` }}
            />
          </div>
        </div>

        {/* Auth/Cabinet button */}
        <div className="sidebar__cabinet">
          {isAuthenticated ? (
            onCabinet && (
              <button className="sidebar__cabinet-btn" onClick={onCabinet}>
                Кабинет
              </button>
            )
          ) : (
            onLogin && (
              <button className="sidebar__cabinet-btn" onClick={onLogin}>
                Войти в аккаунт
              </button>
            )
          )}
        </div>

        {/* Theme toggle */}
        <div className="sidebar__theme">
          <ThemeToggle />
        </div>
      </div>

      {/* Decorative ambient glow */}
      <div className="sidebar__glow" aria-hidden="true" />
    </aside>
  )
})
