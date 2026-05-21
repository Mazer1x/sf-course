import { useEffect, useState } from 'react'
import { useSessionStore } from './store/session'
import { useAuthStore } from './store/auth'
import { SplashScreen } from './components/SplashScreen'
import { ChatView } from './components/ChatView'
import { CustomCursor } from './components/CustomCursor'
import { AuthModal } from './components/AuthModal'
import { CabinetPage } from './pages/CabinetPage'
import { ResetPasswordPage } from './pages/ResetPasswordPage'
import { OfertaPage } from './pages/OfertaPage'
import { useRouter } from './router/useRouter'

export default function App() {
  const {
    sessionId,
    response,
    pendingResume,
    loading,
    error,
    switchedFromCabinet,
    initializeSession,
    startNewSession,
    continueSession,
    submitButton,
  } = useSessionStore()

  const { checkAuth, isAuthenticated, logout } = useAuthStore()
  const { path, query, navigate } = useRouter()
  const [showAuthModal, setShowAuthModal] = useState(false)

  useEffect(() => {
    initializeSession()
    checkAuth()
  }, [initializeSession, checkAuth])

  useEffect(() => {
    const handleExpired = () => {
      void logout()
      setShowAuthModal(true)
    }
    window.addEventListener('auth:session-expired', handleExpired)
    return () => window.removeEventListener('auth:session-expired', handleExpired)
  }, [logout])

  /* Track real viewport height for mobile (Chrome address bar) */
  useEffect(() => {
    const updateVh = () => {
      const vh = window.visualViewport?.height ?? window.innerHeight
      document.documentElement.style.setProperty('--vh', `${vh * 0.01}px`)
    }
    updateVh()
    window.visualViewport?.addEventListener('resize', updateVh)
    window.addEventListener('resize', updateVh)
    return () => {
      window.visualViewport?.removeEventListener('resize', updateVh)
      window.removeEventListener('resize', updateVh)
    }
  }, [])

  /* Route: /cabinet — guard: redirect to / if not authenticated */
  if (path === '/cabinet') {
    if (!isAuthenticated) {
      navigate('/')
      return null
    }
    return (
      <>
        <CustomCursor />
        <CabinetPage navigate={navigate} />
      </>
    )
  }

  /* Route: /oferta */
  if (path === '/oferta') {
    return (
      <>
        <CustomCursor />
        <OfertaPage />
      </>
    )
  }

  /* Route: /reset-password */
  if (path === '/reset-password') {
    const token = query.get('token') ?? ''
    return (
      <>
        <CustomCursor />
        <ResetPasswordPage token={token} />
      </>
    )
  }

  /* Route: / — SplashScreen / ChatView */
  let content: React.ReactNode

  if (loading && !sessionId) {
    content = (
      <div className="app-loading">
        <SplashScreen onStart={() => {}} loading />
      </div>
    )
  } else if (error && !sessionId) {
    content = (
      <div className="app-error">
        <p>Не удалось подключиться к серверу</p>
        <button onClick={() => initializeSession()}>Повторить</button>
      </div>
    )
  } else if (pendingResume) {
    content = (
      <SplashScreen
        onContinue={() => continueSession()}
        onRestart={() => void startNewSession()}
        isAuthenticated={isAuthenticated}
        onLogin={() => setShowAuthModal(true)}
        onCabinet={() => navigate('/cabinet')}
      />
    )
  } else if (response?.state === 'welcome' && !switchedFromCabinet) {
    content = (
      <SplashScreen
        onStart={() => submitButton(0)}
        isAuthenticated={isAuthenticated}
        onLogin={() => setShowAuthModal(true)}
        onCabinet={() => navigate('/cabinet')}
      />
    )
  } else {
    content = (
      <ChatView
        onCabinet={() => navigate('/cabinet')}
        onLogin={() => setShowAuthModal(true)}
      />
    )
  }

  return (
    <>
      <CustomCursor />
      {content}
      {showAuthModal && (
        <AuthModal
          onClose={() => setShowAuthModal(false)}
          onSuccess={() => setShowAuthModal(false)}
        />
      )}
    </>
  )
}
