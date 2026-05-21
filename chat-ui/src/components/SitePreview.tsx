import { useEffect, useRef, useState, useCallback } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import { useSessionStore } from '../store/session'
import './SitePreview.css'

interface Props {
  url: string
  reloadToken?: number
}

type ViewMode = 'desktop' | 'phone'

interface Preset {
  label: string
  w: number
  h: number
}

const DESKTOP_PRESETS: Preset[] = [
  { label: '1920×1080', w: 1920, h: 1080 },
  { label: '1536×864',  w: 1536, h: 864  },
]

const MOBILE_PRESETS: Preset[] = [
  { label: '414×896', w: 414, h: 896 },
  { label: '360×800', w: 360, h: 800 },
  { label: '390×844', w: 390, h: 844 },
  { label: '384×832', w: 384, h: 832 },
  { label: '393×873', w: 393, h: 873 },
  { label: '360×780', w: 360, h: 780 },
]

const MAX_FILL = 0.95
const PHONE_BORDER = 14
const DESKTOP_BASE_H = 21

function useFittedScale(
  containerRef: React.RefObject<HTMLDivElement>,
  logicalW: number,
  logicalH: number,
) {
  const [scale, setScale] = useState(1)

  const recompute = useCallback(() => {
    const el = containerRef.current
    if (!el) return
    const sx = (el.clientWidth  * MAX_FILL) / logicalW
    const sy = (el.clientHeight * MAX_FILL) / logicalH
    setScale(Math.min(sx, sy, 1))
  }, [logicalW, logicalH])

  useEffect(() => {
    recompute()
    const ro = new ResizeObserver(recompute)
    if (containerRef.current) ro.observe(containerRef.current)
    return () => ro.disconnect()
  }, [recompute])

  return scale
}

export function SitePreview({ url, reloadToken = 0 }: Props) {
  const [view, setView] = useState<ViewMode>('desktop')
  const [desktopPresetIdx, setDesktopPresetIdx] = useState(0)
  const [mobilePresetIdx, setMobilePresetIdx] = useState(0)
  const [iframeError, setIframeError] = useState(false)
  const [iframeLoading, setIframeLoading] = useState(false)
  const containerRef = useRef<HTMLDivElement>(null)
  const prevReloadToken = useRef(reloadToken)

  const { generating, editStopped, fetchVersionStatus } = useSessionStore()

  useEffect(() => {
    void fetchVersionStatus()
  }, [fetchVersionStatus])

  useEffect(() => {
    setIframeError(false)
  }, [reloadToken])

  useEffect(() => {
    if (reloadToken !== prevReloadToken.current && reloadToken > 0) {
      setIframeLoading(true)
      prevReloadToken.current = reloadToken
    }
  }, [reloadToken])

  const presets    = view === 'desktop' ? DESKTOP_PRESETS : MOBILE_PRESETS
  const presetIdx  = view === 'desktop' ? desktopPresetIdx : mobilePresetIdx
  const setPresetIdx = view === 'desktop' ? setDesktopPresetIdx : setMobilePresetIdx
  const preset     = presets[presetIdx]

  const logicalW = view === 'desktop' ? preset.w : preset.w + PHONE_BORDER * 2
  const logicalH = view === 'desktop' ? preset.h + DESKTOP_BASE_H : preset.h + PHONE_BORDER * 2

  const scale = useFittedScale(containerRef, logicalW, logicalH)
  const visW  = Math.round(logicalW * scale)
  const visH  = Math.round(logicalH * scale)

  const handleViewSwitch = (next: ViewMode) => {
    setView(next)
    setIframeError(false)
  }

  const isBlurred = (generating && !editStopped) || iframeLoading
  const blurLabel = iframeLoading ? 'Обновляю превью…' : 'Применяю изменения…'

  return (
    <motion.div
      className="sp-root"
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      transition={{ duration: 0.4 }}
    >
      {/* ── Device panel — top right glass pill ── */}
      <div className="sp-device-panel" data-tour="device-toggle">
        <div className="sp-view-toggle">
          <button
            className={`sp-view-btn${view === 'desktop' ? ' sp-view-btn--on' : ''}`}
            onClick={() => handleViewSwitch('desktop')}
            title="Desktop"
          >
            <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
              <rect x="2" y="3" width="20" height="14" rx="2"/>
              <line x1="8" y1="21" x2="16" y2="21"/>
              <line x1="12" y1="17" x2="12" y2="21"/>
            </svg>
          </button>
          <button
            className={`sp-view-btn${view === 'phone' ? ' sp-view-btn--on' : ''}`}
            onClick={() => handleViewSwitch('phone')}
            title="Phone"
          >
            <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
              <rect x="5" y="2" width="14" height="20" rx="2"/>
              <circle cx="12" cy="18" r="1"/>
            </svg>
          </button>
        </div>

        <div className="sp-device-sep" aria-hidden="true" />

        <select
          className="sp-preset-select"
          value={presetIdx}
          onChange={e => setPresetIdx(Number(e.target.value))}
        >
          {presets.map((p, i) => (
            <option key={p.label} value={i}>{p.label}</option>
          ))}
        </select>

        <div className="sp-device-sep" aria-hidden="true" />

        <a
          className="sp-open-btn"
          href={url}
          target="_blank"
          rel="noreferrer"
          title="Открыть в новой вкладке"
        >
          <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
            <path d="M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6"/>
            <polyline points="15 3 21 3 21 9"/>
            <line x1="10" y1="14" x2="21" y2="3"/>
          </svg>
        </a>
      </div>

      {/* ── Stage ── */}
      <div className="sp-stage" ref={containerRef}>
        {iframeError ? (
          <div className="sp-fallback">
            <p>Не удалось загрузить превью</p>
            <a href={url} target="_blank" rel="noreferrer" className="sp-fallback-link">
              Открыть сайт в новой вкладке →
            </a>
          </div>
        ) : (
          <>
            <div className="sp-frame">
              <div
                className={`sp-viewport${isBlurred ? ' sp-viewport--blurred' : ''}`}
                style={{ width: visW, height: visH }}
              >
                {view === 'desktop' ? (
                  <DesktopChrome url={url} preset={preset} scale={scale} reloadToken={reloadToken} onError={() => setIframeError(true)} onLoad={() => setIframeLoading(false)} />
                ) : (
                  <MobileChrome url={url} preset={preset} scale={scale} reloadToken={reloadToken} onError={() => setIframeError(true)} onLoad={() => setIframeLoading(false)} />
                )}
              </div>
            </div>
            <div className="sp-scale-label">
              {Math.round(scale * 100)}%&nbsp;&nbsp;·&nbsp;&nbsp;{preset.w}×{preset.h}
            </div>
          </>
        )}

        <AnimatePresence>
          {isBlurred && (
            <motion.div
              className="sp-blur-overlay"
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              transition={{ duration: 0.25 }}
            >
              <div className="sp-blur-badge">
                <span className="sp-blur-spinner" />
                <span className="sp-blur-label">{blurLabel}</span>
              </div>
            </motion.div>
          )}
        </AnimatePresence>
      </div>
    </motion.div>
  )
}

// ── Laptop chrome ───────────────────────────────────────────────

function DesktopChrome({
  url, preset, scale, reloadToken, onError, onLoad,
}: { url: string; preset: Preset; scale: number; reloadToken: number; onError: () => void; onLoad: () => void }) {
  const wrapW = preset.w
  const wrapH = preset.h + DESKTOP_BASE_H
  const iframeRef = useRef<HTMLIFrameElement>(null)

  useEffect(() => {
    if (iframeRef.current) {
      iframeRef.current.src = reloadToken > 0 ? `${url}?_v=${reloadToken}` : url
    }
  }, [url, reloadToken])

  return (
    <div
      className="laptop-chrome"
      style={{ width: wrapW, height: wrapH, transform: `scale(${scale})`, transformOrigin: 'top left' }}
    >
      <div className="laptop-chrome__screen" style={{ width: preset.w, height: preset.h }}>
        <iframe
          ref={iframeRef}
          className="laptop-chrome__iframe"
          src={reloadToken > 0 ? `${url}?_v=${reloadToken}` : url}
          title="Site preview"
          style={{ width: preset.w, height: preset.h }}
          onError={onError}
          onLoad={onLoad}
        />
      </div>
      <div className="laptop-chrome__base" style={{ width: preset.w }}>
        <div className="laptop-chrome__notch" />
      </div>
    </div>
  )
}

// ── Phone chrome ────────────────────────────────────────────────

function MobileChrome({
  url, preset, scale, reloadToken, onError, onLoad,
}: { url: string; preset: Preset; scale: number; reloadToken: number; onError: () => void; onLoad: () => void }) {
  const iframeRef = useRef<HTMLIFrameElement>(null)

  useEffect(() => {
    if (iframeRef.current) {
      iframeRef.current.src = reloadToken > 0 ? `${url}?_v=${reloadToken}` : url
    }
  }, [url, reloadToken])

  const outerW = preset.w + PHONE_BORDER * 2
  const outerH = preset.h + PHONE_BORDER * 2
  const notchW = Math.round(preset.w * 0.54)

  return (
    <div
      className="phone-chrome"
      style={{ width: outerW, height: outerH, transform: `scale(${scale})`, transformOrigin: 'top left' }}
    >
      <div className="phone-chrome__notch" style={{ width: notchW }} />
      <div className="phone-chrome__btn phone-chrome__btn--left" style={{ top: 110, height: 46 }} />
      <div className="phone-chrome__btn phone-chrome__btn--left" style={{ top: 164, height: 46 }} />
      <div className="phone-chrome__btn phone-chrome__btn--right" style={{ top: 128, height: 64 }} />
      <div className="phone-chrome__screen">
        <iframe
          ref={iframeRef}
          className="phone-chrome__iframe"
          src={reloadToken > 0 ? `${url}?_v=${reloadToken}` : url}
          title="Site preview (mobile)"
          onError={onError}
          onLoad={onLoad}
          style={{ width: preset.w, height: preset.h }}
        />
      </div>
    </div>
  )
}
