import { useEffect, useRef, useMemo, useState, useCallback, useId } from 'react'
import { createPortal } from 'react-dom'
import { motion, AnimatePresence } from 'framer-motion'
import { useSessionStore } from '../store/session'
import { MessageBubble } from './MessageBubble'
import { ButtonGrid } from './ButtonGrid'
import { InputBar } from './InputBar'
import { MediaPickerPanel } from './MediaPickerPanel'
import { EditorTour, TOUR_STORAGE_KEY } from './EditorTour'
import './EditChatPanel.css'

interface Attachment {
  url: string
  type: 'image' | 'video'
  thumb?: string
  description?: string
  describing?: boolean
  width?: number
  height?: number
}

async function detectMediaSize(url: string, type: 'image' | 'video'): Promise<{ width: number; height: number }> {
  try {
    if (type === 'image') {
      return await new Promise(resolve => {
        const img = new Image()
        img.onload = () => resolve({ width: img.naturalWidth, height: img.naturalHeight })
        img.onerror = () => resolve({ width: 0, height: 0 })
        img.src = url
      })
    }
    return await new Promise(resolve => {
      const video = document.createElement('video')
      video.preload = 'metadata'
      video.onloadedmetadata = () => resolve({ width: video.videoWidth, height: video.videoHeight })
      video.onerror = () => resolve({ width: 0, height: 0 })
      video.src = url
    })
  } catch {
    return { width: 0, height: 0 }
  }
}

const NODE_LABELS: Record<string, string> = {
  git_pull:                     'Получаю последнюю версию…',
  classify_edit_request_domain: 'Анализирую задачу…',
  classify_edit_visual:         'Оцениваю изменения…',
  run_screenshots_pre:          'Делаю скриншоты…',
  upload_screenshots_pre:       'Загружаю скриншоты…',
  run_screenshots_loop:         'Проверяю результат…',
  upload_screenshots_loop:      'Загружаю результаты…',
  prepare_edit:                 'Готовлю изменения…',
  clarify_edit_question:        'Уточняю детали…',
  plan_edit_fix:                'Составляю план изменений…',
  investigate_hypotheses:       'Изучаю код…',
  prepare_edit_attachments:     'Обрабатываю прикреплённые файлы…',
  execute_edit_fix:             'Применяю изменения…',
  git_commit_push:              'Сохраняю и публикую…',
  finalize_edit_skip_visual:    'Завершаю…',
  finalize_edit_visual:         'Проверяю результат…',
  delete_screenshots:           'Завершаю…',
}

interface Props {
  deployUrl: string
  onCabinet?: () => void
}

const EDIT_PROMPTS = [
  { sym: '↑', text: 'Заголовок крупнее' },
  { sym: '◑', text: 'Сменить цвета' },
  { sym: '+', text: 'Добавить кнопку' },
  { sym: '↔', text: 'Сделать короче' },
  { sym: '●', text: 'Фон тёмный' },
  { sym: 'Аа', text: 'Шрифт современнее' },
]

const MAX_EDITS = 20

/* ── Circular ring progress ── */
function EditRing({ used, max, gradId }: { used: number; max: number; gradId: string }) {
  const r = 9
  const circ = 2 * Math.PI * r
  const remaining = Math.max(0, 1 - used / max)
  const isLow = max - used <= 5 && used > 0

  return (
    <svg width="24" height="24" viewBox="0 0 24 24" className="ie-ring" aria-hidden="true">
      <defs>
        <linearGradient id={gradId} x1="0" y1="0" x2="1" y2="1">
          {isLow
            ? <><stop offset="0%" stopColor="#f87171"/><stop offset="100%" stopColor="#ef4444"/></>
            : <><stop offset="0%" stopColor="#7c5fff"/><stop offset="100%" stopColor="#a78bfa"/></>}
        </linearGradient>
      </defs>
      <circle cx="12" cy="12" r={r} fill="none" stroke="rgba(120,80,255,0.18)" strokeWidth="2"/>
      <circle
        cx="12" cy="12" r={r}
        fill="none"
        stroke={`url(#${gradId})`}
        strokeWidth="2.2"
        strokeLinecap="round"
        strokeDasharray={`${circ * remaining} ${circ * (1 - remaining)}`}
        style={{ transform: 'rotate(-90deg)', transformOrigin: '12px 12px', transition: 'stroke-dasharray 0.5s cubic-bezier(0.16,1,0.3,1)' }}
      />
    </svg>
  )
}

export function EditChatPanel({ deployUrl: _deployUrl, onCabinet }: Props) {
  const {
    sessionId,
    response, messages, loading, error, generating,
    editClarificationPending, editStopped, editInterrupted, editCurrentNode,
    submitText, submitButton, gotoState, cancelEdit, triggerEdit, resumeEdit,
    rollbackVersion, forwardVersion, versionStatus, versionLoading,
  } = useSessionStore()

  const scrollRef = useRef<HTMLDivElement>(null)
  const [mediaOpen, setMediaOpen] = useState(false)
  const [attachments, setAttachments] = useState<Attachment[]>([])
  const [fillText, setFillText] = useState('')
  const [showTour, setShowTour] = useState(false)
  const gradId = useId().replace(/:/g, 'g')

  useEffect(() => {
    if (!localStorage.getItem(TOUR_STORAGE_KEY)) {
      const t = setTimeout(() => setShowTour(true), 900)
      return () => clearTimeout(t)
    }
  }, [])

  const handleTourDone = useCallback(() => {
    localStorage.setItem(TOUR_STORAGE_KEY, '1')
    setShowTour(false)
  }, [])

  const editMessages = useMemo(() => {
    const startIdx = messages.findIndex(
      m => m.state === 'variant_select' || m.state === 'generate_done' || m.state === 'edit_apply' || m.state === 'edit_describe',
    )
    const slice = startIdx >= 0 ? messages.slice(startIdx) : messages
    // Filter out the auto-generated "Ваш сайт готов" welcome message —
    // the user can see the preview directly; the message adds no value.
    return slice.filter(m => !(m.role === 'bot' && m.state === 'generate_done'))
  }, [messages])

  useEffect(() => {
    const el = scrollRef.current
    if (!el) return
    requestAnimationFrame(() => {
      el.scrollTo({ top: el.scrollHeight, behavior: 'smooth' })
    })
  }, [editMessages.length, loading])

  const handleMediaSelect = useCallback((url: string, type: 'image' | 'video' = 'image', thumb?: string, description?: string) => {
    setMediaOpen(false)
    setAttachments(prev => [...prev, { url, type, thumb, description, describing: false }])
    void detectMediaSize(url, type).then(({ width, height }) => {
      if (!width || !height) return
      setAttachments(prev => prev.map(a => a.url === url ? { ...a, width, height } : a))
    })
  }, [])

  const handleRemoveAttachment = useCallback((url: string) => {
    setAttachments(prev => prev.filter(a => a.url !== url))
  }, [])

  /* Version nav */
  const canGoBack_v  = !!(versionStatus?.can_go_back)
  const canGoForward_v = !!(versionStatus?.can_go_forward)
  const showVersionNav = canGoBack_v || canGoForward_v
  const navDisabled  = versionLoading || generating

  if (!response) return null

  const q     = response.question
  const state = response.state

  const isGenerating = generating || (state === 'edit_apply' && !editClarificationPending && !editStopped)
  const isMultiSelect   = q.step_type === 'multi_select'
  const showQuickReplies = q.buttons.length > 0 && !isGenerating && !editClarificationPending
  const showInput = (q.input_enabled || !!editClarificationPending) && !isGenerating
  const hasBottom = showQuickReplies || showInput

  const editCount   = parseInt(response.answers['_edit_count'] ?? '0', 10)
  const remaining   = MAX_EDITS - editCount

  const lastMsg     = editMessages[editMessages.length - 1]
  const showTyping  = loading && editMessages.length > 0 && lastMsg?.role === 'user'
  const hasUserMessages = editMessages.some(m => m.role === 'user')
  const showSuggestions = showInput && !hasUserMessages && !isGenerating

  return (
    <>
      {mediaOpen && createPortal(
        <div className="ie-media-backdrop" onClick={() => setMediaOpen(false)} />,
        document.body,
      )}

      <AnimatePresence>
        {mediaOpen && (
          <MediaPickerPanel
            onClose={() => setMediaOpen(false)}
            onSelect={(url, type, thumb) => handleMediaSelect(url, type, thumb)}
            sessionId={sessionId ?? undefined}
          />
        )}
      </AnimatePresence>

      {showTour && <EditorTour onDone={handleTourDone} />}

      <motion.div
        className="ie-chat"
        initial={{ opacity: 0 }}
        animate={{ opacity: 1 }}
        transition={{ duration: 0.35, delay: 0.12 }}
      >
        {/* ── Glass header pill ── */}
        <div className="ie-header">
          <div className="ie-header__pill">
            <img
              src={`${import.meta.env.BASE_URL}logo.png`}
              alt="Automatoria"
              className="ie-header__logo"
            />
            <span className="ie-header__brand">AUTOMATORIA</span>

            {onCabinet && (
              <>
                <div className="ie-header__sep" />
                <button className="ie-header__action-btn" onClick={onCabinet} title="Вернуться к сайтам">
                  <svg width="12" height="12" viewBox="0 0 12 12" fill="none" aria-hidden="true">
                    <path d="M7 2L3 6L7 10" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round"/>
                  </svg>
                  Сайты
                </button>
              </>
            )}

            {showVersionNav && (
              <>
                <div className="ie-header__sep" />
                <div className="ie-header__varnav" data-tour="version-nav">
                  <button
                    className="ie-header__ver-btn"
                    onClick={() => void rollbackVersion()}
                    disabled={!canGoBack_v || navDisabled}
                    title="Откатить к предыдущей версии"
                  >
                    <svg width="12" height="12" viewBox="0 0 12 12" fill="none">
                      <path d="M7.5 2L3.5 6L7.5 10" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round"/>
                    </svg>
                  </button>
                  <span className="ie-header__ver-label">
                    {versionLoading
                      ? <span className="ie-header__ver-spinner" />
                      : 'Версии'
                    }
                  </span>
                  <button
                    className="ie-header__ver-btn"
                    onClick={() => void forwardVersion()}
                    disabled={!canGoForward_v || navDisabled}
                    title="Вернуть следующую версию"
                  >
                    <svg width="12" height="12" viewBox="0 0 12 12" fill="none">
                      <path d="M4.5 2L8.5 6L4.5 10" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round"/>
                    </svg>
                  </button>
                </div>
              </>
            )}

            <div className="ie-header__sep" />

            <div
              className={`ie-header__counter${remaining <= 5 && editCount > 0 ? ' ie-header__counter--low' : ''}`}
              data-tour="edit-counter"
              title={`Использовано: ${editCount} из ${MAX_EDITS} правок`}
            >
              <EditRing used={editCount} max={MAX_EDITS} gradId={`ring-${gradId}`} />
              <span className="ie-header__counter-val">{remaining}</span>
            </div>

            <button
              className="ie-header__tour-btn"
              onClick={() => setShowTour(true)}
              title="Тур по редактору"
            >
              <svg width="12" height="12" viewBox="0 0 14 14" fill="none" aria-hidden="true">
                <circle cx="7" cy="7" r="5.5" stroke="currentColor" strokeWidth="1.3"/>
                <path d="M5.5 5.5C5.5 4.67 6.17 4 7 4C7.83 4 8.5 4.67 8.5 5.5C8.5 6.1 8.15 6.62 7.64 6.86C7.25 7.04 7 7.43 7 7.86V8.5" stroke="currentColor" strokeWidth="1.3" strokeLinecap="round"/>
                <circle cx="7" cy="10" r="0.6" fill="currentColor"/>
              </svg>
            </button>
          </div>
        </div>

        {/* ── Bottom stack: convo + input/cancel ── */}
        <div className="ie-bottom">

          {/* Messages + states */}
          <div className="ie-convo" ref={scrollRef}>
            {editMessages.map((msg, i) => (
              <MessageBubble
                key={msg.id}
                message={msg}
                isLast={i === editMessages.length - 1 && msg.role === 'bot'}
                onGotoState={gotoState}
                onSubmitText={submitText}
              />
            ))}

            {(showTyping || (isGenerating && !showTyping)) && (
              <div className="typing-bubble">
                <div className="typing-bubble__avatar">
                  <img src={`${import.meta.env.BASE_URL}logo.png`} alt="" />
                </div>
                <div className="typing-bubble__dots">
                  <span /><span /><span />
                </div>
              </div>
            )}

            <AnimatePresence>
              {editStopped && (
                <motion.div
                  className="ie-stopped-block"
                  initial={{ opacity: 0, y: 6 }}
                  animate={{ opacity: 1, y: 0 }}
                  exit={{ opacity: 0, y: -4 }}
                  transition={{ duration: 0.2 }}
                >
                  <span className="ie-stopped-dot" aria-hidden="true" />
                  <span className="ie-stopped-text">Остановлено</span>
                  <button
                    className={`ie-stopped-btn${!editInterrupted ? ' ie-stopped-btn--waiting' : ''}`}
                    onClick={() => void resumeEdit()}
                    disabled={!editInterrupted}
                  >
                    {editInterrupted ? 'Продолжить' : (
                      <><span className="ie-stopped-spinner" />Ожидание…</>
                    )}
                  </button>
                </motion.div>
              )}
            </AnimatePresence>
          </div>

          {/* Cancel state */}
          {isGenerating && (
            <div className="ie-cancel-glass">
              {error && !generating ? (
                <>
                  <div className="ie-cancel-glass__error">{error}</div>
                  <div className="ie-cancel-glass__row">
                    <button className="ie-cancel-glass__retry" onClick={() => void triggerEdit()}>
                      Попробовать снова
                    </button>
                    <button className="ie-cancel-glass__change" onClick={() => void cancelEdit()}>
                      Изменить запрос
                    </button>
                  </div>
                </>
              ) : (
                <>
                  <div className="ie-cancel-glass__status">
                    <span className="ie-cancel-glass__pulse" aria-hidden="true" />
                    <span>{(editCurrentNode && NODE_LABELS[editCurrentNode]) || 'Генерирую изменения…'}</span>
                  </div>
                  <button className="ie-cancel-glass__cancel-btn" onClick={() => void cancelEdit()}>
                    Отменить
                  </button>
                </>
              )}
            </div>
          )}

          {/* Input glass card */}
          {!isGenerating && hasBottom && (
            <div className="ie-input-glass">
              {error && (
                <div className="ie-input-glass__error">{error}</div>
              )}

              {showSuggestions && (
                <div className="ie-suggestions" data-tour="suggestions">
                  <p className="ie-suggestions__label">Предложения</p>
                  <div className="ie-suggestions__list">
                    {EDIT_PROMPTS.map(({ sym, text }) => (
                      <button
                        key={text}
                        className="ie-suggestion-chip"
                        onClick={() => setFillText(text)}
                        disabled={loading}
                      >
                        <span className="ie-suggestion-chip__sym" aria-hidden="true">{sym}</span>
                        {text}
                      </button>
                    ))}
                  </div>
                </div>
              )}

              {showQuickReplies && (
                <div className="ie-quick-replies">
                  <ButtonGrid
                    buttons={q.buttons}
                    onSelect={submitButton}
                    loading={loading}
                    isMultiSelect={isMultiSelect}
                  />
                </div>
              )}

              {showInput && (
                <>
                  <button
                    className={`ie-media-row${mediaOpen ? ' ie-media-row--open' : ''}`}
                    onClick={() => setMediaOpen(v => !v)}
                    data-tour="media-btn"
                  >
                    <span className="ie-media-row__icon" aria-hidden="true">
                      <svg width="14" height="14" viewBox="0 0 16 16" fill="none">
                        <rect x="1.5" y="3.5" width="13" height="9" rx="1.5" stroke="currentColor" strokeWidth="1.5"/>
                        <circle cx="5.5" cy="6.5" r="1" fill="currentColor"/>
                        <path d="M1.5 11L5 8L7.5 10.5L10 8.5L14.5 11" stroke="currentColor" strokeWidth="1.3" strokeLinecap="round" strokeLinejoin="round"/>
                      </svg>
                    </span>
                    <span className="ie-media-row__text">Медиа — поиск и генерация фото/видео</span>
                    <svg
                      className={`ie-media-row__chevron${mediaOpen ? ' ie-media-row__chevron--open' : ''}`}
                      width="11" height="11" viewBox="0 0 12 12" fill="none" aria-hidden="true"
                    >
                      <path d="M2 4.5L6 8.5L10 4.5" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round"/>
                    </svg>
                  </button>

                  <div data-tour="chat-input">
                    <InputBar
                      hint={q.hint ?? ''}
                      onSubmit={(text) => void submitText(text, undefined, attachments.map(a => ({ url: a.url, type: a.type, description: a.description, width: a.width, height: a.height })))}
                      onSubmitDone={() => setAttachments([])}
                      loading={loading}
                      validationType={null}
                      attachments={attachments}
                      onRemoveAttachment={handleRemoveAttachment}
                      fillText={fillText}
                      onFillConsumed={() => setFillText('')}
                    />
                  </div>
                </>
              )}
            </div>
          )}
        </div>
      </motion.div>
    </>
  )
}
