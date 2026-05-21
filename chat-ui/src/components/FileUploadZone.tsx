import { useState, useRef, useCallback } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import { uploadFile as uploadFileApi } from '../api/client'
import './FileUploadZone.css'

/* File type rules matching backend FILE_TYPE_RULES */
const FILE_RULES: Record<string, { accept: string; hint: string; icon: string }> = {
  logo: {
    accept: '.png,.jpg,.jpeg,.svg,.webp',
    hint: 'PNG, JPG, SVG, WebP',
    icon: '🖼️',
  },
  materials: {
    accept: '.png,.jpg,.jpeg,.svg,.webp,.mp4,.mov,.avi,.pdf,.doc,.docx,.txt,.md,.pptx,.xls,.xlsx',
    hint: 'Изображения, видео, PDF, DOC, PPTX, XLS, MD',
    icon: '📁',
  },
  reviews: {
    accept: '.png,.jpg,.jpeg,.webp,.pdf',
    hint: 'Скриншоты (PNG, JPG, WebP) или PDF',
    icon: '⭐',
  },
  cases: {
    accept: '.png,.jpg,.jpeg,.webp,.mp4,.mov,.pdf,.doc,.docx,.pptx',
    hint: 'Изображения, видео, PDF, DOC, PPTX',
    icon: '📂',
  },
  team_photo: {
    accept: '.png,.jpg,.jpeg,.webp',
    hint: 'Фото: PNG, JPG, WebP',
    icon: '👤',
  },
  certificates: {
    accept: '.png,.jpg,.jpeg,.webp,.pdf',
    hint: 'PNG, JPG, WebP или PDF',
    icon: '📜',
  },
}

export interface UploadedFile {
  id: string
  fileName: string
  url: string
  preview: string | null
  description: string | null
}

function uid(): string {
  return Math.random().toString(36).slice(2)
}

function buildPayload(files: UploadedFile[]): string {
  if (files.length === 0) return ''
  if (files.length === 1) {
    const f = files[0]
    if (f.description !== null) {
      return JSON.stringify({ img: { source: f.url, description: f.description } })
    }
    return f.url
  }
  return JSON.stringify({
    files: files.map(f => ({
      source: f.url,
      ...(f.description ? { description: f.description } : {}),
    })),
  })
}

interface Props {
  fileKey: string
  onUpload: (value: string) => void | Promise<void>
  initialFiles?: UploadedFile[]
}

export function FileUploadZone({ fileKey, onUpload, initialFiles }: Props) {
  const [isDragging, setIsDragging] = useState(false)
  const [files, setFiles] = useState<UploadedFile[]>(initialFiles ?? [])
  const [uploading, setUploading] = useState(false)
  const [uploadError, setUploadError] = useState<string | null>(null)
  const inputRef = useRef<HTMLInputElement>(null)

  const rules = FILE_RULES[fileKey] ?? {
    accept: '*',
    hint: 'Любой файл',
    icon: '📎',
  }

  const handleFile = useCallback(async (file: File) => {
    setUploadError(null)
    setUploading(true)

    let preview: string | null = null
    if (file.type.startsWith('image/')) {
      preview = URL.createObjectURL(file)
    }

    try {
      const uploaded = await uploadFileApi(file, fileKey)
      const newFile: UploadedFile = {
        id: uid(),
        fileName: file.name,
        url: uploaded.url,
        preview,
        description: uploaded.img?.description ?? null,
      }
      setFiles(prev => [...prev, newFile])
    } catch (error) {
      setUploadError((error as Error).message || 'Не удалось загрузить файл')
      if (preview) URL.revokeObjectURL(preview)
    } finally {
      setUploading(false)
    }
  }, [fileKey])

  const handleDrop = useCallback((e: React.DragEvent) => {
    e.preventDefault()
    setIsDragging(false)
    const file = e.dataTransfer.files[0]
    if (file) void handleFile(file)
  }, [handleFile])

  const handleDragOver = useCallback((e: React.DragEvent) => {
    e.preventDefault()
    setIsDragging(true)
  }, [])

  const handleDragLeave = useCallback(() => {
    setIsDragging(false)
  }, [])

  const handleClick = () => {
    inputRef.current?.click()
  }

  const handleChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const files = e.target.files
    if (files) {
      for (const file of Array.from(files)) {
        void handleFile(file)
      }
    }
    // reset so same file can be re-picked
    e.target.value = ''
  }

  const removeFile = (id: string) => {
    setFiles(prev => {
      const removed = prev.find(f => f.id === id)
      if (removed?.preview) URL.revokeObjectURL(removed.preview)
      return prev.filter(f => f.id !== id)
    })
  }

  const handleSubmit = async () => {
    if (files.length === 0) return
    await onUpload(buildPayload(files))
  }

  return (
    <div className="upload-zone-wrapper">
      {/* Chips list */}
      <AnimatePresence initial={false}>
        {files.map(f => (
          <motion.div
            key={f.id}
            className="upload-chip"
            initial={{ opacity: 0, y: -6, scale: 0.96 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={{ opacity: 0, scale: 0.92 }}
            transition={{ duration: 0.18 }}
          >
            {f.preview && (
              <img className="upload-chip__thumb" src={f.preview} alt={f.fileName} />
            )}
            <a
              className="upload-chip__name"
              href={f.url}
              target="_blank"
              rel="noreferrer"
              onClick={e => e.stopPropagation()}
            >
              {f.fileName}
            </a>
            <button
              className="upload-chip__remove"
              onClick={() => removeFile(f.id)}
              title="Удалить"
            >
              ✕
            </button>
          </motion.div>
        ))}
      </AnimatePresence>

      {/* Drop zone */}
      <motion.div
        className={`upload-zone ${isDragging ? 'upload-zone--active' : ''} ${uploading ? 'upload-zone--loading' : ''}`}
        onDrop={handleDrop}
        onDragOver={handleDragOver}
        onDragLeave={handleDragLeave}
        onClick={handleClick}
        initial={{ opacity: 0, scale: 0.97 }}
        animate={{ opacity: 1, scale: 1 }}
        transition={{ duration: 0.3, delay: 0.1 }}
      >
        <input
          ref={inputRef}
          type="file"
          accept={rules.accept}
          multiple
          onChange={handleChange}
          className="upload-zone__input"
        />

        {uploading ? (
          <div className="upload-zone__prompt">
            <span className="upload-zone__icon">⏳</span>
            <p className="upload-zone__label">Загрузка...</p>
          </div>
        ) : uploadError ? (
          <div className="upload-zone__prompt">
            <span className="upload-zone__icon">⚠️</span>
            <p className="upload-zone__label">{uploadError}</p>
            <p className="upload-zone__hint">Нажмите, чтобы попробовать снова</p>
          </div>
        ) : (
          <div className="upload-zone__prompt">
            <span className="upload-zone__icon">{files.length > 0 ? '➕' : rules.icon}</span>
            <p className="upload-zone__label">
              {isDragging ? 'Отпустите файл' : files.length > 0 ? 'Добавить ещё' : 'Нажмите или перетащите'}
            </p>
            <p className="upload-zone__hint">{rules.hint}</p>
          </div>
        )}
      </motion.div>

      {/* Submit button */}
      <AnimatePresence>
        {files.length > 0 && (
          <motion.button
            className="upload-submit-btn"
            onClick={handleSubmit}
            initial={{ opacity: 0, y: 6 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: 4 }}
            transition={{ duration: 0.2 }}
            whileHover={{ scale: 1.02 }}
            whileTap={{ scale: 0.97 }}
          >
            Прикрепить {files.length > 1 ? `(${files.length})` : ''}
          </motion.button>
        )}
      </AnimatePresence>
    </div>
  )
}
