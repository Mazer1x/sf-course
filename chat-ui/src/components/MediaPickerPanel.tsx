import { useState, useRef, useCallback, useEffect } from 'react'
import { createPortal } from 'react-dom'
import { motion, AnimatePresence } from 'framer-motion'
import {
  searchPhotos,
  startImageGeneration,
  pollImageGeneration,
  startVideoGeneration,
  pollVideoGeneration,
  type PhotoResult,
} from '../api/media'
import { uploadFile } from '../api/client'
import './MediaPickerPanel.css'

type Tab = 'search' | 'imggen' | 'vidgen' | 'upload' | 'saved'

interface MediaItem {
  type: 'image' | 'video'
  url: string
  thumb?: string
  alt?: string
  author?: string
  authorUrl?: string
}

interface SavedItem extends MediaItem {
  savedAt: number
}

interface Props {
  onClose: () => void
  onSelect: (url: string, type: 'image' | 'video', thumb?: string, description?: string) => void
  sessionId?: string
}

const SAVED_KEY = 'media_picker_saved'
const MAX_SAVED = 60

function loadSaved(): SavedItem[] {
  try {
    return JSON.parse(localStorage.getItem(SAVED_KEY) || '[]')
  } catch {
    return []
  }
}

function persistItem(item: MediaItem) {
  try {
    const saved = loadSaved()
    if (saved.some(s => s.url === item.url)) return
    saved.unshift({ ...item, savedAt: Date.now() })
    if (saved.length > MAX_SAVED) saved.splice(MAX_SAVED)
    localStorage.setItem(SAVED_KEY, JSON.stringify(saved))
  } catch { /* ignore quota errors */ }
}

function removeSaved(url: string) {
  try {
    const saved = loadSaved().filter(s => s.url !== url)
    localStorage.setItem(SAVED_KEY, JSON.stringify(saved))
  } catch { /* ignore */ }
}

export function MediaPickerPanel({ onClose, onSelect, sessionId }: Props) {
  const [tab, setTab] = useState<Tab>('search')
  const [query, setQuery] = useState('')
  const [orientation, setOrientation] = useState('')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [items, setItems] = useState<MediaItem[]>([])
  const [savedItems, setSavedItems] = useState<SavedItem[]>(() => loadSaved())
  const [selectedUrl, setSelectedUrl] = useState<string | null>(null)
  const [copied, setCopied] = useState(false)
  const [fullscreenIdx, setFullscreenIdx] = useState<number | null>(null)
  const [lightboxLoaded, setLightboxLoaded] = useState(false)
  const abortRef = useRef<AbortController | null>(null)
  const inputRef = useRef<HTMLInputElement>(null)

  const [uploadedItems, setUploadedItems] = useState<MediaItem[]>([])
  const [uploadLoading, setUploadLoading] = useState(false)
  const [uploadError, setUploadError] = useState<string | null>(null)
  const [isDragOver, setIsDragOver] = useState(false)
  const fileInputRef = useRef<HTMLInputElement>(null)

  const displayItems: MediaItem[] = tab === 'saved' ? savedItems : tab === 'upload' ? uploadedItems : items
  const fullscreen = fullscreenIdx !== null ? (displayItems[fullscreenIdx] ?? null) : null

  useEffect(() => {
    if (tab !== 'saved') inputRef.current?.focus()
  }, [tab])

  useEffect(() => {
    setLightboxLoaded(false)
  }, [fullscreenIdx])

  useEffect(() => {
    if (fullscreenIdx === null) return
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') setFullscreenIdx(null)
      else if (e.key === 'ArrowLeft') setFullscreenIdx(i => i !== null && i > 0 ? i - 1 : i)
      else if (e.key === 'ArrowRight') setFullscreenIdx(i => i !== null && i < displayItems.length - 1 ? i + 1 : i)
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [fullscreenIdx, displayItems.length])

  const abort = useCallback(() => {
    abortRef.current?.abort()
    abortRef.current = null
  }, [])

  const handleSearch = useCallback(async () => {
    const q = query.trim()
    if (!q || loading) return
    abort()
    setLoading(true)
    setError(null)
    setItems([])
    setSelectedUrl(null)
    setFullscreenIdx(null)
    try {
      const photos = await searchPhotos(q, 10, orientation || undefined, sessionId)
      setItems(photos.map((p: PhotoResult) => ({
        type: 'image',
        url: p.url,
        thumb: p.thumb_url,
        alt: p.alt,
        author: p.author,
        authorUrl: p.author_url,
      })))
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Не удалось выполнить поиск')
    } finally {
      setLoading(false)
    }
  }, [query, loading, abort, orientation, sessionId])

  const handleGenerateImage = useCallback(async () => {
    const q = query.trim()
    if (!q || loading) return
    abort()
    const ctrl = new AbortController()
    abortRef.current = ctrl
    setLoading(true)
    setError(null)
    setItems([])
    setSelectedUrl(null)
    setFullscreenIdx(null)
    try {
      const job = await startImageGeneration(q)
      const url = await pollImageGeneration(job, ctrl.signal)
      const item: MediaItem = { type: 'image', url, thumb: url, alt: q }
      setItems([item])
      persistItem(item)
      setSavedItems(loadSaved())
    } catch (e: unknown) {
      if (e instanceof DOMException && e.name === 'AbortError') return
      setError(e instanceof Error ? e.message : 'Не удалось сгенерировать изображение')
    } finally {
      setLoading(false)
    }
  }, [query, loading, abort])

  const handleGenerateVideo = useCallback(async () => {
    const q = query.trim()
    if (!q || loading) return
    abort()
    const ctrl = new AbortController()
    abortRef.current = ctrl
    setLoading(true)
    setError(null)
    setItems([])
    setSelectedUrl(null)
    setFullscreenIdx(null)
    try {
      const job = await startVideoGeneration(q)
      const url = await pollVideoGeneration(job, ctrl.signal)
      const item: MediaItem = { type: 'video', url, alt: q }
      setItems([item])
      persistItem(item)
      setSavedItems(loadSaved())
    } catch (e: unknown) {
      if (e instanceof DOMException && e.name === 'AbortError') return
      setError(e instanceof Error ? e.message : 'Не удалось сгенерировать видео')
    } finally {
      setLoading(false)
    }
  }, [query, loading, abort])

  const handleUpload = useCallback(async (files: FileList | File[]) => {
    const fileArray = Array.from(files).filter(f =>
      f.type.startsWith('image/') || f.type.startsWith('video/')
    )
    if (!fileArray.length) return
    setUploadLoading(true)
    setUploadError(null)
    const newItems: MediaItem[] = []
    for (const file of fileArray) {
      try {
        const res = await uploadFile(file, 'materials')
        const url = res.img?.source ?? res.url
        const type: 'image' | 'video' = file.type.startsWith('video/') ? 'video' : 'image'
        const item: MediaItem = { type, url, thumb: url, alt: res.img?.description ?? file.name }
        newItems.push(item)
        persistItem(item)
      } catch (e) {
        setUploadError(e instanceof Error ? e.message : 'Ошибка загрузки')
      }
    }
    if (newItems.length > 0) {
      setUploadedItems(prev => [...newItems, ...prev])
      setSavedItems(loadSaved())
      setSelectedUrl(newItems[0].url)
    }
    setUploadLoading(false)
  }, [])

  const handleDragOver = useCallback((e: React.DragEvent) => {
    e.preventDefault()
    setIsDragOver(true)
  }, [])

  const handleDragLeave = useCallback((e: React.DragEvent) => {
    e.preventDefault()
    setIsDragOver(false)
  }, [])

  const handleDrop = useCallback((e: React.DragEvent) => {
    e.preventDefault()
    setIsDragOver(false)
    void handleUpload(e.dataTransfer.files)
  }, [handleUpload])

  const handleAction = useCallback(() => {
    if (tab === 'search') void handleSearch()
    else if (tab === 'imggen') void handleGenerateImage()
    else if (tab === 'vidgen') void handleGenerateVideo()
  }, [tab, handleSearch, handleGenerateImage, handleGenerateVideo])

  const handleKeyDown = useCallback((e: React.KeyboardEvent) => {
    if (e.key === 'Enter') handleAction()
  }, [handleAction])

  const handleSelectItem = useCallback((url: string) => {
    setSelectedUrl(prev => prev === url ? null : url)
  }, [])

  const handleCopy = useCallback(async () => {
    if (!selectedUrl) return
    try {
      await navigator.clipboard.writeText(selectedUrl)
      setCopied(true)
      setTimeout(() => setCopied(false), 2000)
    } catch { /* fallback: ignore */ }
  }, [selectedUrl])

  const [saved, setSaved] = useState(false)

  const handleSave = useCallback(() => {
    if (!selectedUrl) return
    const activeItems = tab === 'saved' ? savedItems : tab === 'upload' ? uploadedItems : items
    const item = activeItems.find(i => i.url === selectedUrl)
    if (!item) return
    persistItem(item)
    setSavedItems(loadSaved())
    setSaved(true)
    setTimeout(() => setSaved(false), 2000)
  }, [selectedUrl, tab, savedItems, uploadedItems, items])

  const handleInsert = useCallback(() => {
    if (!selectedUrl) return
    const activeItems = tab === 'saved' ? savedItems : tab === 'upload' ? uploadedItems : items
    const item = activeItems.find(i => i.url === selectedUrl)
    onSelect(selectedUrl, item?.type ?? 'image', item?.thumb, item?.alt)
    onClose()
  }, [selectedUrl, tab, savedItems, uploadedItems, items, onSelect, onClose])

  const handleDeleteSaved = useCallback((url: string, e: React.MouseEvent) => {
    e.stopPropagation()
    removeSaved(url)
    setSavedItems(loadSaved())
    if (selectedUrl === url) setSelectedUrl(null)
  }, [selectedUrl])

  const handleOpenFullscreen = useCallback((idx: number, e: React.MouseEvent) => {
    e.stopPropagation()
    setFullscreenIdx(idx)
  }, [])

  const tabLabels: Record<Tab, string> = {
    search: 'Поиск фото',
    imggen: 'Фото AI',
    vidgen: 'Видео AI',
    upload: 'Загрузить',
    saved: 'Сохранённые',
  }
  const placeholders: Record<Tab, string> = {
    search: 'Введите поисковый запрос...',
    imggen: 'Опишите изображение...',
    vidgen: 'Опишите видео...',
    upload: '',
    saved: '',
  }
  const actionLabels: Record<Tab, string> = {
    search: 'Найти',
    imggen: 'Генерировать',
    vidgen: 'Генерировать',
    upload: '',
    saved: '',
  }

  const showSkeleton = loading && displayItems.length === 0 && tab === 'search'

  return (
    <>
      <motion.div
        className="media-picker"
        initial={{ opacity: 0, scale: 0.97 }}
        animate={{ opacity: 1, scale: 1 }}
        exit={{ opacity: 0, scale: 0.97 }}
        transition={{ duration: 0.2, ease: [0.16, 1, 0.3, 1] }}
      >
        {/* Header */}
        <div className="media-picker__header">
          <span className="media-picker__title">Медиа</span>
          <button className="media-picker__close" onClick={onClose} aria-label="Закрыть">
            <svg width="16" height="16" viewBox="0 0 16 16" fill="none">
              <path d="M3 3L13 13M13 3L3 13" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round"/>
            </svg>
          </button>
        </div>

        {/* Tabs */}
        <div className="media-picker__tabs">
          {(['search', 'imggen', 'vidgen', 'upload', 'saved'] as Tab[]).map(t => (
            <button
              key={t}
              className={`media-picker__tab${tab === t ? ' media-picker__tab--active' : ''}`}
              onClick={() => { setTab(t); setItems([]); setError(null); setSelectedUrl(null); setFullscreenIdx(null) }}
            >
              {tabLabels[t]}
              {t === 'saved' && savedItems.length > 0 && (
                <span className="media-picker__tab-badge">{savedItems.length}</span>
              )}
            </button>
          ))}
        </div>

        {/* Search bar — hidden on saved and upload tabs */}
        {tab !== 'saved' && tab !== 'upload' && (
          <div className="media-picker__search-row">
            <input
              ref={inputRef}
              className="media-picker__input"
              placeholder={placeholders[tab]}
              value={query}
              onChange={e => setQuery(e.target.value)}
              onKeyDown={handleKeyDown}
              disabled={loading}
            />
            <button
              className="media-picker__search-btn"
              onClick={handleAction}
              disabled={!query.trim() || loading}
            >
              {loading ? <span className="media-picker__spinner" /> : actionLabels[tab]}
            </button>
          </div>
        )}

        {/* Orientation filter — search tab only */}
        {tab === 'search' && (
          <div className="media-picker__orient-row">
            {([['', 'Все'], ['landscape', 'Пейзаж'], ['portrait', 'Портрет'], ['squarish', 'Квадрат']] as const).map(([val, label]) => (
              <button
                key={val}
                className={`media-picker__orient-btn${orientation === val ? ' media-picker__orient-btn--active' : ''}`}
                onClick={() => setOrientation(val)}
              >
                {label}
              </button>
            ))}
          </div>
        )}

        {/* Results */}
        <div className="media-picker__results">
          {/* Upload drop zone */}
          {tab === 'upload' && (
            <div
              className={`media-picker__upload-zone${isDragOver ? ' media-picker__upload-zone--over' : ''}`}
              onDragOver={handleDragOver}
              onDragLeave={handleDragLeave}
              onDrop={handleDrop}
              onClick={() => !uploadLoading && fileInputRef.current?.click()}
            >
              <input
                ref={fileInputRef}
                type="file"
                accept="image/*,video/*"
                multiple
                className="media-picker__upload-input"
                onChange={e => { if (e.target.files) void handleUpload(e.target.files); e.target.value = '' }}
              />
              {uploadLoading ? (
                <span className="media-picker__upload-spinner" />
              ) : (
                <>
                  <svg width="28" height="28" viewBox="0 0 28 28" fill="none" className="media-picker__upload-icon">
                    <path d="M14 18V10M14 10L10 14M14 10L18 14" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round"/>
                    <rect x="3" y="3" width="22" height="22" rx="5" stroke="currentColor" strokeWidth="1.5" strokeDasharray="4 3"/>
                  </svg>
                  <span className="media-picker__upload-label">Перетащите или нажмите для выбора</span>
                  <span className="media-picker__upload-hint">JPG, PNG, WebP, GIF, MP4, MOV</span>
                </>
              )}
            </div>
          )}

          {uploadError && tab === 'upload' && (
            <div className="media-picker__error">{uploadError}</div>
          )}

          {error && tab !== 'upload' && (
            <div className="media-picker__error">{error}</div>
          )}

          {loading && items.length === 0 && (tab === 'imggen' || tab === 'vidgen') && (
            <div className="media-picker__loading-hint">
              {tab === 'imggen' && 'Генерация займёт ~30-60 секунд...'}
              {tab === 'vidgen' && 'Генерация видео займёт 2-3 минуты...'}
            </div>
          )}

          {!loading && !uploadLoading && !error && displayItems.length === 0 && (
            <div className="media-picker__empty">
              {tab === 'search' && 'Введите запрос для поиска'}
              {tab === 'imggen' && 'Опишите изображение и нажмите «Генерировать»'}
              {tab === 'vidgen' && 'Опишите видео и нажмите «Генерировать»'}
              {tab === 'upload' && 'Загруженные файлы появятся здесь'}
              {tab === 'saved' && 'Сгенерированные изображения и видео будут сохранены здесь'}
            </div>
          )}

          {/* Skeleton grid */}
          {showSkeleton && (
            <div className="media-picker__grid">
              {Array.from({ length: 10 }).map((_, i) => (
                <div key={i} className="media-picker__skeleton" />
              ))}
            </div>
          )}

          {/* Results grid */}
          {!showSkeleton && (
            <div className="media-picker__grid">
              <AnimatePresence>
                {displayItems.map((item, i) => (
                  <motion.div
                    key={item.url}
                    className={`media-picker__item${selectedUrl === item.url ? ' media-picker__item--selected' : ''}`}
                    onClick={() => handleSelectItem(item.url)}
                    initial={{ opacity: 0, scale: 0.95 }}
                    animate={{ opacity: 1, scale: 1 }}
                    transition={{ duration: 0.2, delay: i * 0.04 }}
                  >
                    {item.type === 'video' ? (
                      <video
                        src={item.url}
                        className="media-picker__media"
                        muted
                        playsInline
                        controls={selectedUrl === item.url}
                      />
                    ) : (
                      <img
                        src={item.thumb ?? item.url}
                        alt={item.alt ?? ''}
                        className="media-picker__media media-picker__media--img"
                        loading="lazy"
                        onLoad={e => { (e.currentTarget as HTMLImageElement).style.opacity = '1' }}
                      />
                    )}

                    {/* Expand button */}
                    <button
                      className="media-picker__expand-btn"
                      onClick={e => handleOpenFullscreen(i, e)}
                      aria-label="Развернуть"
                    >
                      <svg width="12" height="12" viewBox="0 0 12 12" fill="none">
                        <path d="M1 4.5V1H4.5M7.5 1H11V4.5M11 7.5V11H7.5M4.5 11H1V7.5" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round"/>
                      </svg>
                    </button>

                    {/* Delete button (saved tab only) */}
                    {tab === 'saved' && (
                      <button
                        className="media-picker__delete-btn"
                        onClick={e => handleDeleteSaved(item.url, e)}
                        aria-label="Удалить"
                      >
                        <svg width="10" height="10" viewBox="0 0 10 10" fill="none">
                          <path d="M1.5 1.5L8.5 8.5M8.5 1.5L1.5 8.5" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round"/>
                        </svg>
                      </button>
                    )}

                    {selectedUrl === item.url && (
                      <div className="media-picker__item-check">
                        <svg width="14" height="14" viewBox="0 0 14 14" fill="none">
                          <path d="M2.5 7L5.5 10L11.5 4" stroke="white" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"/>
                        </svg>
                      </div>
                    )}
                    {item.author && (
                      <div className="media-picker__item-author">{item.author}</div>
                    )}
                  </motion.div>
                ))}
              </AnimatePresence>
            </div>
          )}
        </div>

        {/* Bottom actions */}
        {selectedUrl && (
          <motion.div
            className="media-picker__footer"
            initial={{ opacity: 0, y: 8 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: 8 }}
            transition={{ duration: 0.15 }}
          >
            <button className="media-picker__footer-btn" onClick={handleCopy}>
              {copied ? 'Скопировано!' : 'Копировать URL'}
            </button>
            {tab !== 'saved' && (
              <button className="media-picker__footer-btn" onClick={handleSave}>
                {saved ? 'Сохранено!' : 'Сохранить'}
              </button>
            )}
            <button className="media-picker__footer-btn media-picker__footer-btn--primary" onClick={handleInsert}>
              Вставить в запрос
            </button>
          </motion.div>
        )}
      </motion.div>

      {/* Fullscreen lightbox — rendered in body via portal */}
      {fullscreen && createPortal(
        <div className="media-picker__lightbox" onClick={() => setFullscreenIdx(null)}>
          {/* Prev arrow */}
          {fullscreenIdx !== null && fullscreenIdx > 0 && (
            <button
              className="media-picker__lightbox-nav media-picker__lightbox-nav--prev"
              onClick={e => { e.stopPropagation(); setFullscreenIdx(i => i !== null ? i - 1 : i) }}
              aria-label="Предыдущее"
            >
              <svg width="20" height="20" viewBox="0 0 20 20" fill="none">
                <path d="M13 4L7 10L13 16" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"/>
              </svg>
            </button>
          )}

          <div className="media-picker__lightbox-inner" onClick={e => e.stopPropagation()}>
            {fullscreen.type === 'video' ? (
              <video
                src={fullscreen.url}
                className="media-picker__lightbox-media"
                controls
                autoPlay
                muted
                playsInline
              />
            ) : (
              <div className="media-picker__lightbox-img-wrap">
                {!lightboxLoaded && (
                  <div className="media-picker__lightbox-loading">
                    <span className="media-picker__spinner media-picker__spinner--lg" />
                  </div>
                )}
                <img
                  key={fullscreen.url}
                  src={fullscreen.url}
                  alt={fullscreen.alt ?? ''}
                  className="media-picker__lightbox-media"
                  style={{ opacity: lightboxLoaded ? 1 : 0, transition: 'opacity 0.3s ease' }}
                  onLoad={() => setLightboxLoaded(true)}
                />
              </div>
            )}

            {/* Author attribution */}
            {fullscreen.author && (
              <div className="media-picker__lightbox-meta">
                Photo by{' '}
                {fullscreen.authorUrl
                  ? <a href={fullscreen.authorUrl} target="_blank" rel="noopener noreferrer">{fullscreen.author}</a>
                  : fullscreen.author
                }
                {' '}on Unsplash
              </div>
            )}

            {/* Counter */}
            {displayItems.length > 1 && fullscreenIdx !== null && (
              <div className="media-picker__lightbox-counter">
                {fullscreenIdx + 1} / {displayItems.length}
              </div>
            )}

            <button
              className="media-picker__lightbox-close"
              onClick={() => setFullscreenIdx(null)}
              aria-label="Закрыть"
            >
              <svg width="18" height="18" viewBox="0 0 18 18" fill="none">
                <path d="M3 3L15 15M15 3L3 15" stroke="currentColor" strokeWidth="2" strokeLinecap="round"/>
              </svg>
            </button>
          </div>

          {/* Next arrow */}
          {fullscreenIdx !== null && fullscreenIdx < displayItems.length - 1 && (
            <button
              className="media-picker__lightbox-nav media-picker__lightbox-nav--next"
              onClick={e => { e.stopPropagation(); setFullscreenIdx(i => i !== null ? i + 1 : i) }}
              aria-label="Следующее"
            >
              <svg width="20" height="20" viewBox="0 0 20 20" fill="none">
                <path d="M7 4L13 10L7 16" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"/>
              </svg>
            </button>
          )}
        </div>,
        document.body,
      )}
    </>
  )
}
