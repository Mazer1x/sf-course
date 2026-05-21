import { useState, useMemo, useEffect, useRef } from 'react'
import { AnimatePresence, motion } from 'framer-motion'
import { useSessionStore } from '../store/session'
import { useAuthStore } from '../store/auth'
import { InputBar } from './InputBar'
import { ButtonGrid } from './ButtonGrid'
import { AuthGate } from './AuthGate'
import { VariantSelector } from './VariantSelector'
import { FileUploadZone } from './FileUploadZone'
import './SurveyView.css'

function parseInlineMarkdown(text: string): string {
  return text
    .replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>')
    .replace(/\*(.+?)\*/g, '<em>$1</em>')
    .replace(/`(.+?)`/g, '<code>$1</code>')
}

/* ── Auto-advance rules (same as ChatView) ── */
const AUTO_ADVANCE: Record<string, { target: string; delay: number }> = {
  payment_process: { target: 'deploy', delay: 2500 },
  deploy:          { target: 'done',  delay: 3000 },
}

const STATE_VALIDATION: Record<string, string | undefined> = {
  rkn_fiz_email: 'email', rkn_fiz_phone: 'phone', rkn_fiz_name: 'fio',
  rkn_ip_name: 'fio', rkn_ip_ogrnip: 'ogrnip', rkn_ip_inn: 'inn',
  rkn_ip_email: 'email', rkn_ooo_ogrn: 'ogrn', rkn_ooo_inn: 'inn',
  rkn_ooo_kpp: 'kpp', rkn_ooo_email: 'email',
  contact_telegram: 'telegram', contact_whatsapp: 'phone',
  contact_phone: 'phone', contact_form: 'url',
}

/* ── Generation node → label + progress ── */
interface NodeInfo { label: string; progress: number }
const GENERATION_NODES: Record<string, NodeInfo> = {
  ensure_project_path:   { label: 'Подготавливаю проект…',        progress: 2 },
  fork:                  { label: 'Запускаю процессы…',            progress: 4 },
  prepare_spec_input:    { label: 'Обрабатываю данные…',           progress: 7 },
  semantic_parser:       { label: 'Анализирую бизнес-данные…',     progress: 11 },
  brand_synthesizer:     { label: 'Создаю образ бренда…',          progress: 15 },
  visual_grammar:        { label: 'Разрабатываю стиль…',           progress: 20 },
  typography_director:   { label: 'Подбираю типографику…',         progress: 23 },
  layout_dramaturgy:     { label: 'Планирую макет…',               progress: 27 },
  background_filler:     { label: 'Проектирую фон…',               progress: 30 },
  pic_flow:              { label: 'Планирую визуалы…',             progress: 33 },
  media_slot_plan:       { label: 'Размечаю места для медиа…',     progress: 36 },
  media_agent:           { label: 'Обрабатываю медиа…',            progress: 39 },
  svg_illustrator:       { label: 'Создаю иллюстрации…',           progress: 42 },
  animation_director:    { label: 'Проектирую анимации…',          progress: 45 },
  init_project:          { label: 'Инициализирую проект…',         progress: 48 },
  sync:                  { label: 'Синхронизирую компоненты…',     progress: 51 },
  analyze:               { label: 'Анализирую структуру…',         progress: 53 },
  build_parallel_plan:   { label: 'Составляю план разработки…',    progress: 56 },
  fanout_media:          { label: 'Распределяю медиа-задачи…',     progress: 58 },
  photo_search_media:    { label: 'Подбираю фотографии…',          progress: 61 },
  photo_generate_media:  { label: 'Генерирую изображения…',        progress: 65 },
  video_generate_media:  { label: 'Создаю видео…',                 progress: 68 },
  merge_media_parallel:  { label: 'Собираю медиа…',               progress: 71 },
  stage1_css:            { label: 'Создаю стили сайта…',           progress: 74 },
  stage1_layout:         { label: 'Верстаю страницу…',             progress: 78 },
  stage1_join:           { label: 'Объединяю слои…',               progress: 81 },
  stage2_components:     { label: 'Разрабатываю компоненты…',      progress: 85 },
  stage3_index:          { label: 'Собираю финальную страницу…',   progress: 89 },
  fill_media_parallel:   { label: 'Вставляю медиа в страницу…',   progress: 91 },
  abort_generation:      { label: 'Завершаю генерацию…',           progress: 93 },
  verify_index_imports:  { label: 'Проверяю импорты…',             progress: 95 },
  fix_index_imports_llm: { label: 'Исправляю ошибки импортов…',    progress: 96 },
  deploy_git:            { label: 'Публикую сайт…',                progress: 98 },
  fix_deploy:            { label: 'Финализирую публикацию…',       progress: 99 },
}

interface Props {
  onCabinet?: () => void
  onLogin?: () => void
}

export function SurveyView({ onCabinet, onLogin: _onLogin }: Props = {}) {
  const {
    response, messages, loading, error, generating,
    generationCurrentNode, generationVariants,
    submitText, submitButton, goBack, gotoState,
    triggerGeneration, fetchVariants, cancelGeneration,
  } = useSessionStore()
  const { isAuthenticated } = useAuthStore()

  const advancedRef = useRef<string | null>(null)
  const [variantMode, setVariantMode] = useState<0 | 1>(1) // 0=1 variant, 1=3 variants

  /* ── Derived state ── */
  if (!response) return null
  const q = response.question
  const stepType = q.step_type
  const state = response.state

  const isGenerateMode   = stepType === 'generate_mode'
  const isVariantSelect  = stepType === 'variant_select'
  const isMultiSelect    = stepType === 'multi_select'
  const isFileUpload     = stepType === 'file_upload'
  const isPayment        = stepType === 'payment'
  const isAutoLoading    = !!AUTO_ADVANCE[state] ||
    (state === 'generate_start' && generating) ||
    (state === 'edit_apply' && generating)
  const requiresAuth     = response.requires_auth === true && !isAuthenticated
  const validationType   = STATE_VALIDATION[state] ?? null
  const canGoBack        = response.can_go_back && !isAutoLoading && !generating
  const hasTextAndFile   = isFileUpload && q.input_enabled
  const showInput        = q.input_enabled && !isAutoLoading && !requiresAuth && !isGenerateMode && !generating
  const showButtons      = q.buttons.length > 0 && !isAutoLoading && !isGenerateMode && !isVariantSelect && !requiresAuth

  const showVariants = isVariantSelect && generationVariants && generationVariants.length > 0

  /* ── Generation node → progress ── */
  const nodeInfo = useMemo((): NodeInfo => {
    if (!generationCurrentNode) return { label: 'Генерирую сайт…', progress: 3 }
    return GENERATION_NODES[generationCurrentNode] ?? { label: 'Генерирую сайт…', progress: 3 }
  }, [generationCurrentNode])

  /* ── Auto-advance ── */
  useEffect(() => {
    if (!response) return
    const rule = AUTO_ADVANCE[response.state]
    if (!rule || advancedRef.current === response.state) return
    const t = setTimeout(() => { advancedRef.current = response.state; gotoState(rule.target) }, rule.delay)
    return () => clearTimeout(t)
  }, [response.state, gotoState])

  /* ── Generation trigger ── */
  useEffect(() => {
    if (!response || response.state !== 'generate_start') return
    if (advancedRef.current === response.state) return
    advancedRef.current = response.state
    void triggerGeneration()
  }, [response.state, triggerGeneration])

  /* ── Variant restore on reload ── */
  useEffect(() => {
    if (!response || response.state !== 'variant_select') return
    if (generationVariants) return
    void fetchVariants()
  }, [response.state, generationVariants, fetchVariants])

  /* ── Last bot message (for back-compat with single-question view) ── */
  const lastBotMsg = [...messages].reverse().find(m => m.role === 'bot')
  const questionText = lastBotMsg?.text ?? q.text

  return (
    <div className="sv-root">
      {/* SVG defs: liquid glass distortion + progress ring gradient */}
      <svg width="0" height="0" style={{ position: 'absolute', overflow: 'hidden' }} aria-hidden="true">
        <defs>
          {/* Liquid glass refraction filter — applied via filter: url(#lg-distort) */}
          <filter id="lg-distort" x="-20%" y="-20%" width="140%" height="140%" colorInterpolationFilters="sRGB">
            <feTurbulence type="fractalNoise" baseFrequency="0.012 0.012" numOctaves="2" seed="42" result="noise" />
            <feGaussianBlur in="noise" stdDeviation="3" result="softNoise" />
            <feDisplacementMap in="SourceGraphic" in2="softNoise" scale="28" xChannelSelector="R" yChannelSelector="G" result="displaced" />
          </filter>
          {/* Progress ring gradient */}
          <linearGradient id="sv-ring-gradient" x1="0%" y1="0%" x2="100%" y2="0%">
            <stop offset="0%" stopColor="#4e6fff" />
            <stop offset="100%" stopColor="#7c3aed" />
          </linearGradient>
        </defs>
      </svg>

      {/* ── Atmospheric background ── */}
      <div className="sv-bg" aria-hidden="true">
        <div className="sv-orb sv-orb--1" />
        <div className="sv-orb sv-orb--2" />
        <div className="sv-orb sv-orb--3" />
        <div className="sv-orb sv-orb--4" />
        <div className="sv-grid-lines" />
      </div>

      {/* ── Top bar ── */}
      <header className="sv-topbar">
        <div className="sv-topbar__logo">
          <img src={`${import.meta.env.BASE_URL}logo.png`} alt="Automatoria" />
          <span>Automatoria</span>
        </div>
        <div className="sv-topbar__progress">
          <div className="sv-stage-label">{response.stage}</div>
          <div className="sv-progress-track">
            <motion.div
              className="sv-progress-fill"
              animate={{ width: `${response.progress ?? 0}%` }}
              transition={{ duration: 0.6, ease: 'easeOut' }}
            />
          </div>
          <div className="sv-progress-pct">{Math.round(response.progress ?? 0)}%</div>
        </div>
        {onCabinet && (
          <button className="sv-cabinet-btn" onClick={onCabinet} title="К списку сайтов">
            <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
              <rect x="3" y="3" width="7" height="7" rx="1"/>
              <rect x="14" y="3" width="7" height="7" rx="1"/>
              <rect x="3" y="14" width="7" height="7" rx="1"/>
              <rect x="14" y="14" width="7" height="7" rx="1"/>
            </svg>
            Мои сайты
          </button>
        )}
      </header>

      {/* ── Main stage ── */}
      <main className="sv-main">
        <AnimatePresence mode="wait">

          {/* ══ Generation overlay ══ */}
          {generating && (
            <motion.div
              key="gen-overlay"
              className="sv-gen-overlay"
              initial={{ opacity: 0, scale: 0.96 }}
              animate={{ opacity: 1, scale: 1 }}
              exit={{ opacity: 0, scale: 0.96 }}
              transition={{ duration: 0.35, ease: [0.16, 1, 0.3, 1] }}
            >
              <div className="sv-gen-card">
                {/* Ring */}
                <div className="sv-gen-ring">
                  <svg viewBox="0 0 100 100" className="sv-gen-ring__svg">
                    <circle cx="50" cy="50" r="44" className="sv-gen-ring__track" />
                    <motion.circle
                      cx="50" cy="50" r="44"
                      className="sv-gen-ring__fill"
                      strokeDasharray={`${2 * Math.PI * 44}`}
                      animate={{ strokeDashoffset: 2 * Math.PI * 44 * (1 - nodeInfo.progress / 100) }}
                      transition={{ duration: 0.8, ease: 'easeOut' }}
                    />
                  </svg>
                  <span className="sv-gen-ring__pct">{nodeInfo.progress}%</span>
                </div>

                <h2 className="sv-gen-title">Создаю ваш сайт</h2>

                <AnimatePresence mode="wait">
                  <motion.p
                    key={nodeInfo.label}
                    className="sv-gen-node-label"
                    initial={{ opacity: 0, y: 6 }}
                    animate={{ opacity: 1, y: 0 }}
                    exit={{ opacity: 0, y: -6 }}
                    transition={{ duration: 0.25 }}
                  >
                    {nodeInfo.label}
                  </motion.p>
                </AnimatePresence>

                {/* Progress bar */}
                <div className="sv-gen-bar-track">
                  <motion.div
                    className="sv-gen-bar-fill"
                    animate={{ width: `${nodeInfo.progress}%` }}
                    transition={{ duration: 0.8, ease: 'easeOut' }}
                  />
                </div>

                <button
                  className="sv-gen-stop"
                  onClick={() => void cancelGeneration()}
                >
                  Остановить
                </button>
              </div>
            </motion.div>
          )}

          {/* ══ Question card ══ */}
          {!generating && (
            <motion.div
              key="question-card"
              className="sv-card-wrapper"
              initial={{ opacity: 0, y: 28 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -16 }}
              transition={{ duration: 0.45, ease: [0.16, 1, 0.3, 1] }}
            >
              <div className="sv-card">
                {/* Glass highlight */}
                <div className="sv-card__shine" aria-hidden="true" />

                {/* Question */}
                <AnimatePresence mode="wait">
                  <motion.h2
                    key={questionText}
                    className="sv-card__question"
                    initial={{ opacity: 0, y: 10 }}
                    animate={{ opacity: 1, y: 0 }}
                    exit={{ opacity: 0 }}
                    transition={{ duration: 0.3 }}
                    dangerouslySetInnerHTML={{ __html: parseInlineMarkdown(questionText) }}
                  />
                </AnimatePresence>

                {/* ── Generate mode: variant picker ── */}
                {isGenerateMode && (
                  <div className="sv-gen-mode">
                    <div className="sv-gen-mode__toggle">
                      <button
                        className={`sv-gen-mode__opt${variantMode === 0 ? ' sv-gen-mode__opt--on' : ''}`}
                        onClick={() => setVariantMode(0)}
                        disabled={loading}
                      >
                        <span className="sv-gen-mode__icon">⚡</span>
                        <span className="sv-gen-mode__name">1 вариант</span>
                        <span className="sv-gen-mode__sub">Быстрее</span>
                      </button>
                      <button
                        className={`sv-gen-mode__opt${variantMode === 1 ? ' sv-gen-mode__opt--on' : ''}`}
                        onClick={() => setVariantMode(1)}
                        disabled={loading}
                      >
                        <span className="sv-gen-mode__icon">✦</span>
                        <span className="sv-gen-mode__name">3 варианта</span>
                        <span className="sv-gen-mode__sub">Выбор лучшего</span>
                      </button>
                      <div className={`sv-gen-mode__slider sv-gen-mode__slider--${variantMode === 0 ? 'left' : 'right'}`} />
                    </div>

                    <button
                      className="sv-cta-btn"
                      onClick={() => submitButton(variantMode)}
                      disabled={loading}
                    >
                      {loading ? (
                        <span className="sv-cta-btn__spinner" />
                      ) : (
                        <>
                          <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                            <polygon points="5 3 19 12 5 21 5 3"/>
                          </svg>
                          Генерировать
                        </>
                      )}
                    </button>
                  </div>
                )}

                {/* ── Variant selector ── */}
                {showVariants && (
                  <div className="sv-variants">
                    <VariantSelector variants={generationVariants!} />
                  </div>
                )}

                {/* ── Auth gate ── */}
                {requiresAuth && (
                  <AuthGate onAuthSuccess={() => triggerGeneration()} />
                )}

                {/* ── Auto-loading ── */}
                {isAutoLoading && !generating && (
                  <div className="sv-auto-loading">
                    <span className="sv-auto-loading__spinner" />
                    <span>Обрабатываю…</span>
                  </div>
                )}

                {/* ── File upload zone ── */}
                {isFileUpload && q.file_key && !isAutoLoading && !requiresAuth && (
                  <FileUploadZone
                    fileKey={q.file_key}
                    onUpload={submitText}
                  />
                )}

                {/* ── Quick replies ── */}
                {showButtons && (
                  <div className="sv-buttons">
                    <ButtonGrid
                      buttons={q.buttons}
                      onSelect={submitButton}
                      loading={loading}
                      isMultiSelect={isMultiSelect}
                    />
                  </div>
                )}

                {/* ── Text/file divider ── */}
                {hasTextAndFile && (
                  <div className="sv-divider">или введите текстом</div>
                )}

                {/* ── Text input ── */}
                {showInput && (
                  <div className="sv-input-row">
                    <InputBar
                      hint={isPayment ? 'Промокод (если есть)' : (q.hint ?? '')}
                      onSubmit={submitText}
                      loading={loading}
                      validationType={validationType}
                    />
                  </div>
                )}

                {error && (
                  <div className="sv-error">{error}</div>
                )}
              </div>

              {/* Back button — outside card */}
              {canGoBack && (
                <button className="sv-back-btn" onClick={goBack} disabled={loading}>
                  <svg width="16" height="16" viewBox="0 0 16 16" fill="none">
                    <path d="M10 3L5 8L10 13" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round"/>
                  </svg>
                  Назад
                </button>
              )}
            </motion.div>
          )}

        </AnimatePresence>
      </main>
    </div>
  )
}
