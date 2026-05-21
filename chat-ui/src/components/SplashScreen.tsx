import { motion } from 'framer-motion'
import './SplashScreen.css'

interface Props {
  onStart?: () => void
  onContinue?: () => void
  onRestart?: () => void
  loading?: boolean
  isAuthenticated?: boolean
  onLogin?: () => void
  onCabinet?: () => void
}

export function SplashScreen({ onStart, onContinue, onRestart, loading, isAuthenticated, onLogin, onCabinet }: Props) {
  const showResumeBranch = Boolean(onContinue && onRestart)

  return (
    <div className="splash">
      {/* Atmospheric background orbs */}
      <div className="splash__bg" aria-hidden="true">
        <div className="splash__orb splash__orb--1" />
        <div className="splash__orb splash__orb--2" />
        <div className="splash__orb splash__orb--3" />
      </div>

      <motion.div
        className="splash__content"
        initial={{ opacity: 0, y: 30, scale: 0.97 }}
        animate={{ opacity: 1, y: 0, scale: 1 }}
        transition={{ duration: 0.9, ease: [0.16, 1, 0.3, 1] }}
      >
        {/* Logo */}
        <motion.div
          className="splash__logo-wrap"
          initial={{ scale: 0.6, opacity: 0 }}
          animate={{ scale: 1, opacity: 1 }}
          transition={{ duration: 0.7, delay: 0.2, ease: [0.34, 1.56, 0.64, 1] }}
        >
          <img
            src={`${import.meta.env.BASE_URL}logo.png`}
            alt="Automatoria"
            className="splash__logo"
          />
        </motion.div>

        {/* Title */}
        <motion.h1
          className="splash__title"
          initial={{ opacity: 0, y: 16 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.6, delay: 0.4 }}
        >
          Automatoria
        </motion.h1>

        {/* Subtitle */}
        <motion.p
          className="splash__subtitle"
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          transition={{ duration: 0.5, delay: 0.6 }}
        >
          Соберём сайт как в агентстве —
          <br />сначала смысл, потом форма.
        </motion.p>

        {/* CTA */}
        {showResumeBranch ? (
          <motion.div
            className="splash__branch"
            initial={{ opacity: 0, y: 16 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.5, delay: 0.8 }}
          >
            <button
              className="splash__cta"
              onClick={onContinue}
              disabled={loading}
            >
              Продолжить диалог
            </button>
            <button
              className="splash__cta splash__cta--secondary"
              onClick={onRestart}
              disabled={loading}
            >
              Начать заново
            </button>
          </motion.div>
        ) : (
          <motion.button
            className="splash__cta"
            onClick={onStart}
            disabled={loading}
            initial={{ opacity: 0, y: 16 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.5, delay: 0.8 }}
            whileHover={{ scale: 1.04, boxShadow: '0 0 40px var(--c-accent-glow)' }}
            whileTap={{ scale: 0.97 }}
          >
            {loading ? (
              <span className="splash__spinner" />
            ) : (
              <>
                Начать бриф
                <svg width="18" height="18" viewBox="0 0 18 18" fill="none" style={{ marginLeft: 8 }}>
                  <path d="M3 9H15M15 9L10 4M15 9L10 14" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"/>
                </svg>
              </>
            )}
          </motion.button>
        )}

        {/* Auth link */}
        <motion.div
          className="splash__auth"
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          transition={{ duration: 0.4, delay: 1.0 }}
        >
          {isAuthenticated ? (
            <button className="splash__auth-link" onClick={onCabinet}>
              Личный кабинет →
            </button>
          ) : (
            <button className="splash__auth-link" onClick={onLogin}>
              Войти в аккаунт
            </button>
          )}
        </motion.div>

        {/* Trust signals */}
        <motion.div
          className="splash__trust"
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          transition={{ duration: 0.4, delay: 1.1 }}
        >
          <span>Бесплатный бриф</span>
          <span className="splash__dot" />
          <span>~10 минут</span>
          <span className="splash__dot" />
          <span>Без регистрации</span>
        </motion.div>

        {/* Legal */}
        <motion.div
          className="splash__legal"
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          transition={{ duration: 0.4, delay: 1.2 }}
        >
          <a href="/oferta" className="splash__legal-link">Публичная оферта</a>
        </motion.div>
      </motion.div>
    </div>
  )
}
