import { useEffect } from 'react'
import { useAuthStore } from '../store/auth'
import { useSessionStore } from '../store/session'
import { useCabinetStore } from '../store/cabinet'
import './CabinetPage.css'

interface Props {
  navigate: (path: string) => void
}

const STATUS_LABELS: Record<string, string> = {
  active: 'Активна',
  completed: 'Завершена',
  draft: 'Черновик',
}

function formatDate(isoStr: string): string {
  const date = new Date(isoStr)
  return date.toLocaleDateString('ru-RU', {
    day: '2-digit',
    month: '2-digit',
    year: 'numeric',
  })
}

export function CabinetPage({ navigate }: Props) {
  const { user, logout } = useAuthStore()
  const { resetSession, startNewSession, switchSession } = useSessionStore()
  const { sessions, loading, error, loadSessions } = useCabinetStore()

  useEffect(() => {
    void loadSessions()
  }, [loadSessions])

  const handleNewDialog = async () => {
    resetSession()
    await startNewSession(true)
    navigate('/')
  }

  const handleOpenSession = async (sessionId: string) => {
    await switchSession(sessionId)
    navigate('/')
  }

  const handleLogout = async () => {
    await logout()
    navigate('/')
  }

  return (
    <div className="cabinet">
      <header className="cabinet__header">
        <div className="cabinet__brand">
          <span className="cabinet__title">Личный кабинет</span>
          {user && <span className="cabinet__email">{user.email}</span>}
        </div>
        <button className="cabinet__logout" onClick={() => void handleLogout()}>
          Выйти
        </button>
      </header>

      <main className="cabinet__main">
        <div className="cabinet__actions">
          <button
            className="cabinet__new-btn"
            onClick={() => void handleNewDialog()}
          >
            + Новый диалог
          </button>
        </div>

        <section className="cabinet__sessions">
          <h2 className="cabinet__section-title">Мои диалоги</h2>

          {loading && (
            <div className="cabinet__state">
              <span className="cabinet__state-text">Загрузка...</span>
            </div>
          )}

          {!loading && error && (
            <div className="cabinet__state cabinet__state--error">
              <span className="cabinet__state-text">{error}</span>
              <button className="cabinet__retry" onClick={() => void loadSessions()}>
                Повторить
              </button>
            </div>
          )}

          {!loading && !error && sessions.length === 0 && (
            <div className="cabinet__state">
              <span className="cabinet__state-text">У вас пока нет диалогов</span>
            </div>
          )}

          {!loading && !error && sessions.length > 0 && (
            <ul className="cabinet__list">
              {sessions.map((session) => (
                <li key={session.session_id} className="cabinet__item">
                  <div className="cabinet__item-info">
                    <span className="cabinet__item-date">
                      {formatDate(session.created_at)}
                    </span>
                    <span className={`cabinet__item-status cabinet__item-status--${session.status}`}>
                      {STATUS_LABELS[session.status] ?? session.status}
                    </span>
                    <span className="cabinet__item-sites">
                      {session.sites_count} {session.sites_count === 1 ? 'сайт' : 'сайтов'}
                    </span>
                    <div className="cabinet__item-progress">
                      <div className="cabinet__item-progress-track">
                        <div
                          className="cabinet__item-progress-fill"
                          style={{ width: `${session.progress}%` }}
                        />
                      </div>
                      <span className="cabinet__item-progress-label">{session.progress}%</span>
                    </div>
                  </div>
                  <button
                    className="cabinet__open-btn"
                    onClick={() => void handleOpenSession(session.session_id)}
                  >
                    Открыть
                  </button>
                </li>
              ))}
            </ul>
          )}
        </section>
      </main>
    </div>
  )
}
