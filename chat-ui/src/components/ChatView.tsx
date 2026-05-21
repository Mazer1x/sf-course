import { useEffect, useRef } from 'react'
import { AnimatePresence, motion } from 'framer-motion'
import { useSessionStore } from '../store/session'
import { EditChatPanel } from './EditChatPanel'
import { SitePreview } from './SitePreview'
import { SurveyView } from './SurveyView'
import './ChatView.css'

interface ChatViewProps {
  onCabinet?: () => void
  onLogin?: () => void
}

export function ChatView({ onCabinet, onLogin }: ChatViewProps = {}) {
  const {
    response,
    triggerEdit, siteVersion,
  } = useSessionStore()

  const advancedRef = useRef<string | null>(null)

  const deployUrl = response?.answers['_deploy_url'] ?? ''
  const isEditingMode = !!(
    (response?.state === 'generate_done' ||
     response?.state === 'edit_describe' || response?.state === 'edit_apply') && deployUrl
  )

  /* ── Edit trigger ── */
  useEffect(() => {
    if (!response || response.state !== 'edit_apply') {
      advancedRef.current = null
      return
    }
    if (advancedRef.current === response.state) return
    advancedRef.current = response.state
    void triggerEdit()
  }, [response?.state, triggerEdit])

  if (!response) return null

  return (
    <AnimatePresence mode="wait">
      {!isEditingMode ? (
        <motion.div
          key="survey"
          style={{ position: 'fixed', inset: 0 }}
          exit={{ opacity: 0 }}
          transition={{ duration: 0.3 }}
        >
          <SurveyView onCabinet={onCabinet} onLogin={onLogin} />
        </motion.div>
      ) : (
        <motion.div
          key="editing"
          className="editing-layout"
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          transition={{ duration: 0.2 }}
        >
          <SitePreview url={deployUrl} reloadToken={siteVersion} />
          <EditChatPanel deployUrl={deployUrl} onCabinet={onCabinet} />
        </motion.div>
      )}
    </AnimatePresence>
  )
}
