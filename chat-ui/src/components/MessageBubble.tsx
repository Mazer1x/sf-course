import { useEffect, memo } from 'react'
import { motion } from 'framer-motion'
import type { ChatMessage } from '../store/session'
import type { SessionStateResponse } from '../api/types'
import { useSessionStore } from '../store/session'
import { FileUploadZone } from './FileUploadZone'
import type { UploadedFile } from './FileUploadZone'
import './MessageBubble.css'

/* Auto-advance states (bot shows loader, not interactive) */
const AUTO_STATES = new Set(['generate_start', 'payment_process', 'deploy'])

interface Props {
  message: ChatMessage
  isLast: boolean
  onGotoState: (target: string, userMessage?: string) => void
  onSubmitText: (text: string) => void
}

/* ── Parse markdown-like text ── */
function parseText(text: string): string {
  return text
    .replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>')
    .replace(/_(.*?)_/g, '<em>$1</em>')
    .replace(/\n/g, '<br/>')
}

function uid(): string {
  return Math.random().toString(36).slice(2)
}

/** Parse stored file answer (JSON or plain URL) into UploadedFile list */
function parseStoredFiles(stored: string | undefined): UploadedFile[] {
  if (!stored) return []
  const s = stored.trim()
  if (s.startsWith('{')) {
    try {
      const p = JSON.parse(s) as Record<string, unknown>
      if (p.img && typeof p.img === 'object') {
        const img = p.img as { source?: string; description?: string }
        if (img.source) {
          return [{
            id: uid(),
            url: img.source,
            fileName: img.source.split('/').pop() ?? 'файл',
            preview: null,
            description: img.description ?? null,
          }]
        }
      }
      if (Array.isArray(p.files)) {
        return (p.files as Array<{ source?: string; description?: string }>)
          .filter(f => f.source)
          .map(f => ({
            id: uid(),
            url: f.source!,
            fileName: f.source!.split('/').pop() ?? 'файл',
            preview: null,
            description: f.description ?? null,
          }))
      }
    } catch { /* ignore */ }
  }
  if (s.startsWith('http')) {
    return [{
      id: uid(),
      url: s,
      fileName: s.split('/').pop() ?? 'файл',
      preview: null,
      description: null,
    }]
  }
  return []
}

/** Extract display URL and filename from a summary value */
function parseSummaryFileValue(value: string): { url: string; name: string } | null {
  const s = value.trim()
  if (s.startsWith('{')) {
    try {
      const p = JSON.parse(s) as Record<string, unknown>
      if (p.img && typeof p.img === 'object') {
        const img = p.img as { source?: string }
        if (img.source) return { url: img.source, name: img.source.split('/').pop() ?? 'файл' }
      }
      if (Array.isArray(p.files) && p.files.length > 0) {
        const f = (p.files as Array<{ source?: string }>)[0]
        if (f.source) return { url: f.source, name: f.source.split('/').pop() ?? 'файл' }
      }
    } catch { /* ignore */ }
  }
  if (s.startsWith('http')) {
    return { url: s, name: s.split('/').pop() ?? 'файл' }
  }
  return null
}

export function MessageBubble({ message, isLast, onGotoState, onSubmitText }: Props) {
  const { forwardWebhook } = useSessionStore()
  const isBot = message.role === 'bot'
  const isActive = isBot && isLast
  const stepType = message.question?.step_type
  const resp = message.sessionResponse

  /* Special states (only for the active/last bot message) */
  const isSummary = isActive && (
    stepType === 'strategy_summary' ||
    stepType === 'design_summary' ||
    stepType === 'rkn_summary'
  )
  const isDone = isActive && stepType === 'done'
  const isFeedback = isActive && stepType === 'feedback'
  const isEditApply = isActive && stepType === 'edit_apply'
  const isAutoLoading = isActive && AUTO_STATES.has(message.state)
  const isFileUpload = isActive && stepType === 'file_upload'

  /* Trigger webhook forwarding on done */
  useEffect(() => {
    if (isDone) forwardWebhook()
  }, [isDone, forwardWebhook])

  /* Pre-fill files from saved answer when editing */
  const initialFiles: UploadedFile[] = isFileUpload && resp
    ? parseStoredFiles(resp.answers[message.question?.file_key ?? ''])
    : []

  /* ── User message ── */
  if (!isBot) {
    const userFiles = parseStoredFiles(message.text)
    return (
      <motion.div
        className="bubble bubble--user"
        initial={{ opacity: 0, y: 10, scale: 0.97 }}
        animate={{ opacity: 1, y: 0, scale: 1 }}
        transition={{ duration: 0.25, ease: [0.16, 1, 0.3, 1] }}
      >
        <div className="bubble__body">
          {userFiles.length > 0 ? (
            <div className="bubble__files">
              {userFiles.map(f => (
                <a
                  key={f.id}
                  className="bubble__file-chip"
                  href={f.url}
                  target="_blank"
                  rel="noreferrer"
                >
                  📎 {f.fileName}
                </a>
              ))}
            </div>
          ) : (
            <p className="bubble__text">{message.text}</p>
          )}
        </div>
      </motion.div>
    )
  }

  /* ── Bot message ── */
  return (
    <motion.div
      className={`bubble bubble--bot ${isDone ? 'bubble--celebration' : ''}`}
      initial={{ opacity: 0, y: 14 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.35, ease: [0.16, 1, 0.3, 1] }}
    >
      <div className="bubble__avatar">
        <img src={`${import.meta.env.BASE_URL}logo.png`} alt="" />
      </div>

      <div className="bubble__body">
        {/* Auto-loading spinner */}
        {isAutoLoading ? (
          <div className="bubble__loader">
            <div className="bubble__spinner" />
            <span dangerouslySetInnerHTML={{ __html: parseText(message.text) }} />
          </div>

        /* Done celebration */
        ) : isDone || isFeedback ? (
          <DoneContent text={message.text} isDone={isDone} />

        /* Summary table */
        ) : isSummary && resp ? (
          <SummaryContent response={resp} text={message.text} />

        /* Edit apply */
        ) : isEditApply ? (
          <EditApplyContent />

        /* Regular text */
        ) : (
          <div
            className="bubble__text"
            dangerouslySetInnerHTML={{ __html: parseText(message.text) }}
          />
        )}

        {/* File upload zone (embedded in bubble) */}
        {isFileUpload && message.question?.file_key && (
          <div className="bubble__upload">
            <FileUploadZone
              fileKey={message.question.file_key}
              onUpload={onSubmitText}
              initialFiles={initialFiles}
            />
          </div>
        )}
      </div>
    </motion.div>
  )
}

/* ═══════════════════════════════════════
   Sub-components (embedded in bubbles)
   ═══════════════════════════════════════ */

/* ── Done / Feedback content ── */
const DoneContent = memo(function DoneContent({ text, isDone }: { text: string; isDone: boolean }) {
  return (
    <div className="done-content">
      {isDone && (
        <motion.div
          className="done-content__icon"
          initial={{ scale: 0, rotate: -20 }}
          animate={{ scale: 1, rotate: 0 }}
          transition={{ type: 'spring', stiffness: 260, damping: 15, delay: 0.2 }}
        >
          🎉
        </motion.div>
      )}
      <div
        className="done-content__text"
        dangerouslySetInnerHTML={{ __html: parseText(text) }}
      />
    </div>
  )
})

/* ── Summary table ── */
const SummaryContent = memo(function SummaryContent({ response, text }: { response: SessionStateResponse; text: string }) {
  const { summary } = response

  return (
    <div className="summary-content">
      {text && (
        <div
          className="summary-content__title"
          dangerouslySetInnerHTML={{ __html: parseText(text) }}
        />
      )}
      {summary && summary.length > 0 && (
        <div className="summary-content__table">
          {summary.map((row, i) => {
            const fileLink = parseSummaryFileValue(row.value)
            return (
              <motion.div
                key={row.key}
                className="summary-content__row"
                initial={{ opacity: 0, x: -8 }}
                animate={{ opacity: 1, x: 0 }}
                transition={{ duration: 0.2, delay: i * 0.03 }}
              >
                <span className="summary-content__label">{row.label}</span>
                {fileLink ? (
                  <a
                    className="summary-content__value summary-content__value--link"
                    href={fileLink.url}
                    target="_blank"
                    rel="noreferrer"
                  >
                    {fileLink.name}
                  </a>
                ) : (
                  <span className="summary-content__value">{row.value}</span>
                )}
              </motion.div>
            )
          })}
        </div>
      )}
    </div>
  )
})

/* ── Edit apply ── */
const EditApplyContent = memo(function EditApplyContent() {
  return (
    <div className="bubble__loader">
      <div className="bubble__spinner" />
      <span>Применяю изменения...</span>
    </div>
  )
})
