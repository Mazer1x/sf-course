import { useEffect, useState, useCallback } from 'react'
import { createPortal } from 'react-dom'
import { motion, AnimatePresence } from 'framer-motion'
import './EditorTour.css'

export const TOUR_STORAGE_KEY = 'automatoria_editor_tour_v2'

interface TourStep {
  target: string
  title: string
  body: string
  side: 'top' | 'bottom' | 'left' | 'right'
}

const STEPS: TourStep[] = [
  {
    target: 'edit-counter',
    title: 'Запас правок',
    body: 'Каждый запрос расходует одну правку. Всего доступно 20 — тратьте их осмысленно.',
    side: 'left',
  },
  {
    target: 'suggestions',
    title: 'Быстрые команды',
    body: 'Один клик — и запрос готов. Идеально для типовых изменений вроде смены цвета или шрифта.',
    side: 'top',
  },
  {
    target: 'media-btn',
    title: 'Медиа и генерация',
    body: 'Прикрепите референс-фото, добавьте видео или сгенерируйте изображение прямо здесь.',
    side: 'top',
  },
  {
    target: 'chat-input',
    title: 'Описывайте изменение',
    body: 'Напишите что нужно изменить — чем точнее описание, тем лучше результат от ИИ.',
    side: 'top',
  },
  {
    target: 'device-toggle',
    title: 'Проверяйте на устройствах',
    body: 'Переключайтесь между Desktop и Phone. Убедитесь, что сайт выглядит идеально везде.',
    side: 'bottom',
  },
]

interface TargetRect {
  top: number; left: number; width: number; height: number
}

function getRect(target: string): TargetRect | null {
  const el = document.querySelector(`[data-tour="${target}"]`)
  if (!el) return null
  const r = el.getBoundingClientRect()
  return { top: r.top, left: r.left, width: r.width, height: r.height }
}

interface TooltipPos {
  top?: number; bottom?: number; left?: number; right?: number
  arrowSide: 'top' | 'bottom' | 'left' | 'right'
  arrowOffset: number
}

const TIP_W = 300
const TIP_H = 170
const GAP = 14
const PAD = 16

function calcPos(rect: TargetRect, side: TourStep['side']): TooltipPos {
  const vw = window.innerWidth
  const vh = window.innerHeight

  let actualSide = side
  if (side === 'bottom' && rect.top + rect.height + GAP + TIP_H > vh) actualSide = 'top'
  if (side === 'top' && rect.top - GAP - TIP_H < 0) actualSide = 'bottom'
  if (side === 'right' && rect.left + rect.width + GAP + TIP_W > vw) actualSide = 'left'
  if (side === 'left' && rect.left - GAP - TIP_W < PAD) actualSide = 'right'

  if (actualSide === 'bottom' || actualSide === 'top') {
    let left = rect.left + rect.width / 2 - TIP_W / 2
    left = Math.max(PAD, Math.min(left, vw - TIP_W - PAD))
    const arrowOffset = Math.max(20, Math.min(rect.left + rect.width / 2 - left, TIP_W - 20))
    if (actualSide === 'bottom') {
      return { top: rect.top + rect.height + GAP, left, arrowSide: 'top', arrowOffset }
    }
    return { bottom: vh - rect.top + GAP, left, arrowSide: 'bottom', arrowOffset }
  }

  let top = rect.top + rect.height / 2 - TIP_H / 2
  top = Math.max(PAD, Math.min(top, vh - TIP_H - PAD))
  const arrowOffset = Math.max(20, Math.min(rect.top + rect.height / 2 - top, TIP_H - 20))
  if (actualSide === 'right') {
    return { top, left: rect.left + rect.width + GAP, arrowSide: 'left', arrowOffset }
  }
  return { top, right: vw - rect.left + GAP, arrowSide: 'right', arrowOffset }
}

interface Props {
  onDone: () => void
}

export function EditorTour({ onDone }: Props) {
  const [step, setStep] = useState(0)
  const [rect, setRect] = useState<TargetRect | null>(null)
  const [pos, setPos] = useState<TooltipPos | null>(null)
  const refresh = useCallback((s: number) => {
    const r = getRect(STEPS[s].target)
    setRect(r)
    setPos(r ? calcPos(r, STEPS[s].side) : null)
  }, [])

  useEffect(() => {
    // Small delay so the DOM settles after step-change animation before measuring
    const t = setTimeout(() => refresh(step), 40)
    const onResize = () => refresh(step)
    window.addEventListener('resize', onResize)
    return () => {
      clearTimeout(t)
      window.removeEventListener('resize', onResize)
    }
  }, [step, refresh])

  const next = () => {
    if (step < STEPS.length - 1) setStep(s => s + 1)
    else onDone()
  }
  const skip = () => onDone()

  const SPOT_PAD = 10
  const spotStyle = rect ? {
    top: rect.top - SPOT_PAD,
    left: rect.left - SPOT_PAD,
    width: rect.width + SPOT_PAD * 2,
    height: rect.height + SPOT_PAD * 2,
  } : null

  return createPortal(
    <div className="et-overlay">
      {spotStyle && (
        <div
          className="et-spotlight"
          style={spotStyle}
          onClick={skip}
        />
      )}
      <AnimatePresence mode="wait">
        {pos && (
          <motion.div
            key={step}
            className="et-tooltip"
            style={{
              top: pos.top,
              bottom: pos.bottom,
              left: pos.left,
              right: pos.right,
            }}
            initial={{
              opacity: 0,
              scale: 0.93,
              y: pos.arrowSide === 'top' ? -10 : pos.arrowSide === 'bottom' ? 10 : 0,
              x: pos.arrowSide === 'left' ? -10 : pos.arrowSide === 'right' ? 10 : 0,
            }}
            animate={{ opacity: 1, scale: 1, y: 0, x: 0 }}
            exit={{ opacity: 0, scale: 0.93 }}
            transition={{ duration: 0.2, ease: [0.16, 1, 0.3, 1] }}
          >
            <div
              className={`et-arrow et-arrow--${pos.arrowSide}`}
              style={
                pos.arrowSide === 'top' || pos.arrowSide === 'bottom'
                  ? { left: pos.arrowOffset - 7 }
                  : { top: pos.arrowOffset - 7 }
              }
            />

            <div className="et-step-badge">
              <span className="et-step-num">{String(step + 1).padStart(2, '0')}</span>
              <span className="et-step-total">/ {STEPS.length}</span>
            </div>

            <h3 className="et-title">{STEPS[step].title}</h3>
            <p className="et-body">{STEPS[step].body}</p>

            <div className="et-footer">
              <div className="et-dots">
                {STEPS.map((_, i) => (
                  <button
                    key={i}
                    className={`et-dot${i === step ? ' et-dot--active' : i < step ? ' et-dot--done' : ''}`}
                    onClick={() => setStep(i)}
                    aria-label={`Шаг ${i + 1}`}
                  />
                ))}
              </div>
              <div className="et-actions">
                <button className="et-skip" onClick={skip}>Пропустить</button>
                <button className="et-next" onClick={next}>
                  {step === STEPS.length - 1 ? 'Начать работу' : 'Дальше'}
                  {step < STEPS.length - 1 && (
                    <svg width="13" height="13" viewBox="0 0 13 13" fill="none" aria-hidden>
                      <path d="M2.5 6.5H10.5M10.5 6.5L7 3M10.5 6.5L7 10" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round"/>
                    </svg>
                  )}
                </button>
              </div>
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>,
    document.body,
  )
}
