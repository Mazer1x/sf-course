import { useState, useRef, useEffect, useMemo, useCallback } from 'react'
import { motion } from 'framer-motion'
import { useVoiceInput } from '../hooks/useVoiceInput'
import './InputBar.css'

interface AttachmentItem {
  url: string
  type: 'image' | 'video'
  thumb?: string
  describing?: boolean
}

interface Props {
  hint: string
  onSubmit: (text: string) => void
  onSubmitDone?: () => void
  loading?: boolean
  validationType?: string | null
  attachments?: AttachmentItem[]
  onRemoveAttachment?: (url: string) => void
  fillText?: string
  onFillConsumed?: () => void
}

/* ── Russian phone formatter: +7 XXX XXX XX XX ── */
function formatRuPhone(input: string): string {
  let digits = input.replace(/\D/g, '')
  if (digits.startsWith('8') && digits.length > 1) digits = '7' + digits.slice(1)
  if (digits.length > 0 && !digits.startsWith('7')) digits = '7' + digits
  digits = digits.slice(0, 11)
  if (digits.length === 0) return ''
  let r = '+' + digits[0]
  if (digits.length > 1) r += ' ' + digits.slice(1, 4)
  if (digits.length > 4) r += ' ' + digits.slice(4, 7)
  if (digits.length > 7) r += ' ' + digits.slice(7, 9)
  if (digits.length > 9) r += ' ' + digits.slice(9, 11)
  return r
}

/* Validation patterns matching backend */
const VALIDATORS: Record<string, { test: (v: string) => boolean; hint: string }> = {
  email: {
    test: (v) => /^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$/.test(v),
    hint: 'email@example.com',
  },
  phone: {
    test: (v) => { const d = v.replace(/\D/g, ''); return d.length >= 4 },
    hint: '+7 XXX XXX XX XX',
  },
  telegram: {
    test: (v) =>
      /^@?[a-zA-Z][a-zA-Z0-9_]{3,31}$/.test(v) ||
      /^(https?:\/\/)?(t\.me|telegram\.me)\/[a-zA-Z0-9_]{4,32}$/.test(v),
    hint: '@username или t.me/username',
  },
  url: {
    test: (v) => /^(https?:\/\/)?.+\..+/.test(v),
    hint: 'example.com',
  },
  inn: {
    test: (v) => { const d = v.replace(/\D/g, ''); return d.length === 10 || d.length === 12 },
    hint: '10 или 12 цифр',
  },
  ogrn: {
    test: (v) => v.replace(/\D/g, '').length === 13,
    hint: '13 цифр',
  },
  ogrnip: {
    test: (v) => v.replace(/\D/g, '').length === 15,
    hint: '15 цифр',
  },
  kpp: {
    test: (v) => v.replace(/\D/g, '').length === 9,
    hint: '9 цифр',
  },
  fio: {
    test: (v) => {
      const words = v.trim().split(/\s+/)
      return words.length >= 3 && words.every(w => /^[A-ZА-ЯЁ]/.test(w))
    },
    hint: 'Иванов Иван Иванович',
  },
}

/* Single-line validation types — keep <input> for these */
const SINGLELINE_TYPES = new Set(['phone', 'email', 'inn', 'ogrn', 'ogrnip', 'kpp', 'fio', 'url', 'telegram'])

export function InputBar({ hint, onSubmit, onSubmitDone, loading, validationType, attachments, onRemoveAttachment, fillText, onFillConsumed }: Props) {
  const [value, setValue] = useState('')
  const inputRef = useRef<HTMLInputElement>(null)
  const textareaRef = useRef<HTMLTextAreaElement>(null)

  const isPhone = validationType === 'phone'
  const isMultiline = !validationType || !SINGLELINE_TYPES.has(validationType)

  /* Fill input from external source (e.g. suggestion chips) */
  useEffect(() => {
    if (!fillText) return
    setValue(fillText)
    onFillConsumed?.()
    setTimeout(() => {
      if (isMultiline) {
        const el = textareaRef.current
        if (el) { el.focus(); el.setSelectionRange(el.value.length, el.value.length) }
      } else {
        const el = inputRef.current
        if (el) { el.focus(); el.setSelectionRange(el.value.length, el.value.length) }
      }
    }, 0)
  }, [fillText]) // eslint-disable-line react-hooks/exhaustive-deps

  const handleVoiceResult = useCallback((text: string) => {
    setValue(prev => (prev ? prev + ' ' + text : text))
    if (isMultiline) textareaRef.current?.focus()
    else inputRef.current?.focus()
  }, [isMultiline])
  const voice = useVoiceInput(handleVoiceResult)

  /* Auto-focus on mount and after each loading cycle */
  useEffect(() => {
    if (!loading) {
      const t = setTimeout(() => {
        if (isMultiline) textareaRef.current?.focus()
        else inputRef.current?.focus()
      }, 80)
      return () => clearTimeout(t)
    }
  }, [loading, isMultiline])

  /* Auto-resize textarea */
  useEffect(() => {
    const el = textareaRef.current
    if (!el) return
    el.style.height = 'auto'
    el.style.height = `${el.scrollHeight}px`
  }, [value])

  const validator = useMemo(() => {
    return validationType ? VALIDATORS[validationType] : null
  }, [validationType])

  const isValid = useMemo(() => {
    if (!validator || !value.trim()) return false
    return validator.test(value.trim())
  }, [validator, value])

  const handleChangeInput = useCallback((e: React.ChangeEvent<HTMLInputElement>) => {
    if (isPhone) setValue(formatRuPhone(e.target.value))
    else setValue(e.target.value)
  }, [isPhone])

  const handleChangeTextarea = useCallback((e: React.ChangeEvent<HTMLTextAreaElement>) => {
    setValue(e.target.value)
  }, [])

  const handleSubmit = useCallback(() => {
    const trimmed = value.trim()
    const hasAttachments = (attachments?.length ?? 0) > 0
    if (!trimmed && !hasAttachments) return
    if (loading) return
    if (validator && trimmed && !validator.test(trimmed)) return
    onSubmit(trimmed)
    onSubmitDone?.()
    setValue('')
    if (textareaRef.current) {
      textareaRef.current.style.height = 'auto'
    }
  }, [value, loading, onSubmit, onSubmitDone, validator, attachments])

  const handleKeyDown = useCallback((e: React.KeyboardEvent) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault()
      handleSubmit()
    }
  }, [handleSubmit])

  const hasAttachments = (attachments?.length ?? 0) > 0

  let barClass = 'chat-input'
  if (isMultiline) barClass += ' chat-input--multiline'
  if (isValid) barClass += ' chat-input--valid'
  else if (validator && value.trim().length > 0) barClass += ' chat-input--invalid'
  if (hasAttachments) barClass += ' chat-input--has-attachments'

  return (
    <motion.div
      className={barClass}
      initial={{ opacity: 0, y: 10 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.25, delay: 0.1 }}
    >
      {hasAttachments && (
        <div className="chat-input__attachments">
          {attachments!.map(att => (
            <div key={att.url} className="chat-input__attachment">
              {att.type === 'video' ? (
                <video src={att.url} className="chat-input__attachment-thumb" muted playsInline />
              ) : (
                <img src={att.thumb ?? att.url} alt="" className="chat-input__attachment-thumb" />
              )}
              {att.describing && <span className="chat-input__attachment-loader" />}
              <button
                className="chat-input__attachment-remove"
                onClick={() => onRemoveAttachment?.(att.url)}
                aria-label="Удалить вложение"
                type="button"
              >
                <svg width="8" height="8" viewBox="0 0 8 8" fill="none">
                  <path d="M1 1L7 7M7 1L1 7" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round"/>
                </svg>
              </button>
            </div>
          ))}
        </div>
      )}
      {isMultiline ? (
        <textarea
          ref={textareaRef}
          className="chat-input__field chat-input__field--textarea"
          placeholder={hint || 'Ваш ответ...'}
          value={value}
          onChange={handleChangeTextarea}
          onKeyDown={handleKeyDown}
          disabled={loading}
          rows={1}
          autoComplete="off"
        />
      ) : (
        <input
          ref={inputRef}
          className="chat-input__field"
          type={isPhone ? 'tel' : 'text'}
          inputMode={isPhone ? 'tel' : undefined}
          placeholder={hint || 'Ваш ответ...'}
          value={value}
          onChange={handleChangeInput}
          onKeyDown={handleKeyDown}
          disabled={loading}
          autoComplete={isPhone ? 'tel' : 'off'}
          aria-describedby={validator ? 'input-validation-hint' : undefined}
          aria-invalid={validator && value.trim().length > 0 ? !isValid : undefined}
        />
      )}
      {validator && value.trim().length > 0 && !isValid && (
        <span id="input-validation-hint" className="chat-input__hint" role="alert">
          Формат: {validator.hint}
        </span>
      )}
      {voice.isSupported && (
        <button
          className={`chat-input__mic${voice.state === 'recording' ? ' chat-input__mic--active' : ''}${voice.state === 'processing' ? ' chat-input__mic--busy' : ''}`}
          onClick={voice.toggle}
          disabled={loading || voice.state === 'processing'}
          aria-label={voice.state === 'recording' ? 'Остановить запись' : 'Голосовой ввод'}
          type="button"
        >
          {voice.state === 'processing' ? (
            <span className="chat-input__spinner" />
          ) : (
            <svg width="18" height="18" viewBox="0 0 24 24" fill="none">
              <rect x="9" y="2" width="6" height="12" rx="3" stroke="currentColor" strokeWidth="2" />
              <path d="M5 11a7 7 0 0 0 14 0" stroke="currentColor" strokeWidth="2" strokeLinecap="round" />
              <path d="M12 19v3M9 22h6" stroke="currentColor" strokeWidth="2" strokeLinecap="round" />
            </svg>
          )}
        </button>
      )}
      <button
        className="chat-input__send"
        onClick={handleSubmit}
        disabled={(!value.trim() && !hasAttachments) || loading || (!!validator && !!value.trim() && !isValid)}
        aria-label="Отправить"
      >
        {loading ? (
          <span className="chat-input__spinner" />
        ) : (
          <svg width="18" height="18" viewBox="0 0 18 18" fill="none">
            <path d="M3 9H15M15 9L10 4M15 9L10 14" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"/>
          </svg>
        )}
      </button>
    </motion.div>
  )
}
