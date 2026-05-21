import { create } from 'zustand'
import type { SessionStateResponse, QuestionResponse, VersionStatusData } from '../api/types'
import * as api from '../api/client'

/* ── Chat message model ── */

export interface ChatMessage {
  id: string
  role: 'bot' | 'user'
  text: string
  state: string
  question?: QuestionResponse
  sessionResponse?: SessionStateResponse
}

/* ── Store ── */

export interface GenerationVariant {
  deploy_url: string
  project_path: string
  error?: string
}

interface SessionState {
  sessionId: string | null
  response: SessionStateResponse | null
  pendingResume: SessionStateResponse | null
  messages: ChatMessage[]
  loading: boolean
  error: string | null
  generating: boolean
  switchedFromCabinet: boolean
  editClarificationPending: string | null  // clarification question from edit_graph, null when not pending
  editStopped: boolean                   // true after user cancels — shows "Остановлено" block with retry
  editInterrupted: boolean               // true once poll confirms interrupted status — enables "Продолжить"
  editCurrentNode: string | null         // currently-executing LangGraph node name, null when idle
  generationCurrentNode: string | null   // current node during site generation
  versionStatus: VersionStatusData | null
  versionLoading: boolean
  siteVersion: number                   // incremented after rollback/forward to force iframe reload
  generationVariants: GenerationVariant[] | null

  initializeSession: () => Promise<void>
  startNewSession: (fromCabinet?: boolean) => Promise<void>
  continueSession: () => Promise<void>
  submitText: (text: string, displayText?: string, attachments?: Array<{ url: string; type: string; description?: string; width?: number; height?: number }>) => Promise<void>
  submitButton: (index: number) => Promise<void>
  goBack: () => Promise<void>
  gotoState: (target: string, userMessage?: string) => Promise<void>
  forwardWebhook: () => Promise<void>
  triggerGeneration: () => Promise<void>
  triggerEdit: () => Promise<void>
  resumeEdit: () => Promise<void>
  fetchVariants: () => Promise<void>
  selectVariant: (index: number) => Promise<void>
  switchSession: (sessionId: string) => Promise<void>
  resetSession: () => void
  fetchVersionStatus: () => Promise<void>
  rollbackVersion: () => Promise<void>
  forwardVersion: () => Promise<void>
  cancelEdit: () => void
  cancelGeneration: () => Promise<void>
}

function uid(): string {
  return Math.random().toString(36).slice(2) + Date.now().toString(36)
}

function makeBotMsg(resp: SessionStateResponse): ChatMessage {
  return {
    id: uid(),
    role: 'bot',
    text: resp.question.text,
    state: resp.state,
    question: resp.question,
    sessionResponse: resp,
  }
}

/* In-flight request controller -- aborts previous request on new action */
let activeController: AbortController | null = null

/* Monotonically incrementing counter — cancels edit poll loops on increment */
let editGeneration = 0

function freshSignal(): AbortSignal {
  activeController?.abort()
  activeController = new AbortController()
  return activeController.signal
}

function isAborted(e: unknown): boolean {
  return e instanceof DOMException && e.name === 'AbortError'
}

const GENERATION_POLL_INTERVAL = 5000
const GENERATION_MAX_POLLS = 300 // 25 minutes max

export const useSessionStore = create<SessionState>((set, get) => {
  /* ── Shared edit polling ── */
  // Polls /edit-status after startEdit or submitEditClarification.
  // Handles clarification_required by showing the question and waiting for user input.
  const pollEditUntilDone = (sessionId: string): void => {
    const myGeneration = ++editGeneration
    let polls = 0
    let networkErrors = 0
    const MAX_NETWORK_ERRORS = 3

    const poll = async (): Promise<void> => {
      if (editGeneration !== myGeneration) return
      polls++
      if (polls > GENERATION_MAX_POLLS) {
        set({ generating: false, error: 'Edit timed out' })
        return
      }

      let status: Record<string, unknown>
      try {
        status = await api.getEditStatus(sessionId)
        networkErrors = 0
      } catch (e) {
        if (isAborted(e)) return
        networkErrors++
        if (networkErrors >= MAX_NETWORK_ERRORS) {
          set({ generating: false, error: (e as Error).message })
          return
        }
        setTimeout(() => { void poll() }, GENERATION_POLL_INTERVAL)
        return
      }

      const st = status.status as string | undefined

      if (st === 'running' || st === 'pending' || st === 'not_started') {
        set({ editCurrentNode: (status.current_node as string | null) ?? null })
        setTimeout(() => { void poll() }, GENERATION_POLL_INTERVAL)
        return
      }

      // edit_graph needs clarification before it can apply the edit
      if (st === 'clarification_required') {
        const question = (status.clarification_question as string | undefined)
          ?? 'Уточни, пожалуйста, что именно нужно изменить.'
        const botMsg: ChatMessage = {
          id: uid(),
          role: 'bot',
          text: question,
          state: get().response?.state ?? 'edit_apply',
        }
        set((s) => ({
          messages: [...s.messages, botMsg],
          generating: false,
          editClarificationPending: question,
        }))
        return
      }

      if (st === 'interrupted') {
        if (get().editStopped) {
          // User cancelled — graph reached checkpoint, enable "Продолжить"
          set({ editInterrupted: true })
        } else {
          // Auto-resume: graph paused but user didn't cancel
          try {
            await api.resumeEdit(sessionId)
          } catch (e) {
            if (isAborted(e)) return
            set({ generating: false, error: (e as Error).message })
            return
          }
          setTimeout(() => { void poll() }, GENERATION_POLL_INTERVAL)
        }
        return
      }

      if (st === 'error' || st === 'limit_reached') {
        set({ generating: false, editStopped: false, editCurrentNode: null, error: 'Произошла ошибка, повторите запрос' })
        return
      }

      // success — refresh session and show completion message
      try {
        const resp = await api.getSession(sessionId)
        const doneMsg: ChatMessage = {
          id: uid(),
          role: 'bot',
          text: 'Готово! Правки применены. Можете внести ещё изменения или продолжить.',
          state: resp.state,
          question: resp.question,
        }
        set((s) => ({
          response: resp,
          messages: [...s.messages, doneMsg],
          generating: false,
          editStopped: false,
          editCurrentNode: null,
          siteVersion: s.siteVersion + 1,
        }))
        void get().fetchVersionStatus()
      } catch (e) {
        if (isAborted(e)) return
        set({ generating: false, error: (e as Error).message })
      }
    }

    setTimeout(() => { void poll() }, GENERATION_POLL_INTERVAL)
  }

  return ({
  sessionId: null,
  response: null,
  pendingResume: null,
  messages: [],
  loading: false,
  error: null,
  generating: false,
  switchedFromCabinet: false,
  editClarificationPending: null,
  editStopped: false,
  editInterrupted: false,
  editCurrentNode: null,
  generationCurrentNode: null,
  versionStatus: null,
  versionLoading: false,
  siteVersion: 0,
  generationVariants: null,

  /* ── App entry: detect active session and offer branch ── */
  initializeSession: async () => {
    set({ loading: true, error: null })
    try {
      const resp = await api.getActiveSession(freshSignal())
      set({
        pendingResume: resp,
        loading: false,
      })
    } catch (e) {
      if (isAborted(e)) return
      if (e instanceof api.ApiError && e.status === 404) {
        await get().startNewSession()
        return
      }
      set({ loading: false, error: (e as Error).message })
    }
  },

  startNewSession: async (fromCabinet = false) => {
    set({ loading: true, error: null })
    try {
      const resp = await api.createSession('web', freshSignal())
      set({
        sessionId: resp.session_id,
        response: resp,
        pendingResume: null,
        messages: [makeBotMsg(resp)],
        loading: false,
        switchedFromCabinet: fromCabinet,
      })
    } catch (e) {
      if (isAborted(e)) return
      set({ loading: false, error: (e as Error).message })
    }
  },

  continueSession: async () => {
    const { pendingResume } = get()
    if (!pendingResume) return
    set({
      sessionId: pendingResume.session_id,
      response: pendingResume,
      pendingResume: null,
      messages: [makeBotMsg(pendingResume)],
      loading: false,
      error: null,
    })
  },

  /* ── Submit free text answer ── */
  submitText: async (text: string, displayText?: string, attachments?: Array<{ url: string; type: string; description?: string; width?: number; height?: number }>) => {
    const { sessionId, response, loading, editClarificationPending } = get()
    if (!sessionId || !response || loading) return

    const MAX_TEXT_LENGTH = 15_000
    if (text.length > MAX_TEXT_LENGTH) {
      set({ error: `Текст слишком длинный: ${text.length.toLocaleString('ru-RU')} символов. Максимум — ${MAX_TEXT_LENGTH.toLocaleString('ru-RU')}. Сократите текст и отправьте снова.` })
      return
    }

    // If edit_graph asked for clarification, route this text as the clarification answer
    if (editClarificationPending !== null) {
      const userMsg: ChatMessage = {
        id: uid(),
        role: 'user',
        text: displayText ?? text,
        state: response.state,
      }
      set((s) => ({ messages: [...s.messages, userMsg], generating: true, editClarificationPending: null, error: null }))

      try {
        await api.submitEditClarification(sessionId, text)
      } catch (e) {
        if (isAborted(e)) return
        set({ generating: false, error: (e as Error).message })
        return
      }

      pollEditUntilDone(sessionId)
      return
    }

    const userMsg: ChatMessage = {
      id: uid(),
      role: 'user',
      text: displayText ?? text,
      state: response.state,
    }
    set((s) => ({
      messages: [...s.messages, userMsg],
      loading: true,
      error: null,
    }))

    try {
      const resp = await api.submitAnswer(sessionId, { text, attachments: attachments?.length ? attachments : undefined }, freshSignal())
      set((s) => ({
        response: resp,
        messages: [...s.messages, makeBotMsg(resp)],
        loading: false,
      }))
    } catch (e) {
      if (isAborted(e)) return
      set({ loading: false, error: (e as Error).message })
    }
  },

  /* ── Submit button click ── */
  submitButton: async (index: number) => {
    const { sessionId, response, loading } = get()
    if (!sessionId || !response || loading) return

    const btn = response.question.buttons[index]
    const isToggle = btn?.action === 'toggle'
    const isFromWelcome = response.state === 'welcome'

    if (!isFromWelcome && !isToggle) {
      const userMsg: ChatMessage = {
        id: uid(),
        role: 'user',
        text: btn.text,
        state: response.state,
      }
      set((s) => ({ messages: [...s.messages, userMsg] }))
    }

    set({ loading: true, error: null })

    try {
      const resp = await api.submitAnswer(sessionId, { button_index: index }, freshSignal())

      if (isToggle) {
        set((s) => {
          const msgs = [...s.messages]
          for (let i = msgs.length - 1; i >= 0; i--) {
            if (msgs[i].role === 'bot') {
              msgs[i] = {
                ...msgs[i],
                question: resp.question,
                sessionResponse: resp,
              }
              break
            }
          }
          return { response: resp, messages: msgs, loading: false }
        })
        return
      }

      set((s) => ({
        response: resp,
        messages: [...s.messages, makeBotMsg(resp)],
        loading: false,
      }))
    } catch (e) {
      if (isAborted(e)) return
      set({ loading: false, error: (e as Error).message })
    }
  },

  /* ── Go back ── */
  goBack: async () => {
    const { sessionId, loading } = get()
    if (!sessionId || loading) return
    set({ loading: true, error: null })

    try {
      const resp = await api.goBack(sessionId, freshSignal())
      set((s) => {
        const msgs = [...s.messages]
        if (msgs.length > 0 && msgs[msgs.length - 1].role === 'bot') msgs.pop()
        if (msgs.length > 0 && msgs[msgs.length - 1].role === 'user') msgs.pop()
        for (let i = msgs.length - 1; i >= 0; i--) {
          if (msgs[i].role === 'bot') {
            msgs[i] = {
              ...msgs[i],
              text: resp.question.text,
              question: resp.question,
              sessionResponse: resp,
            }
            break
          }
        }
        return { response: resp, messages: msgs, loading: false }
      })
    } catch (e) {
      if (isAborted(e)) return
      set({ loading: false, error: (e as Error).message })
    }
  },

  /* ── Jump to a specific state ── */
  gotoState: async (target: string, userMessage?: string) => {
    const { sessionId, response, loading } = get()
    if (!sessionId || loading) return

    if (userMessage && response) {
      const userMsg: ChatMessage = {
        id: uid(),
        role: 'user',
        text: userMessage,
        state: response.state,
      }
      set((s) => ({ messages: [...s.messages, userMsg] }))
    }

    set({ loading: true, error: null })
    try {
      const resp = await api.gotoState(sessionId, target, freshSignal())
      set((s) => ({
        response: resp,
        messages: [...s.messages, makeBotMsg(resp)],
        loading: false,
      }))
    } catch (e) {
      if (isAborted(e)) return
      set({ loading: false, error: (e as Error).message })
    }
  },

  /* ── Forward completed session to webhook ── */
  forwardWebhook: async () => {
    const { sessionId } = get()
    if (!sessionId) return
    try {
      await api.forwardSession(sessionId)
    } catch {
      /* silent */
    }
  },

  /* ── Trigger site generation and poll until done ── */
  triggerGeneration: async () => {
    const { sessionId, generating } = get()
    if (!sessionId || generating) return

    set({ generating: true, error: null })
    try {
      await api.startGeneration(sessionId)
    } catch (e) {
      if (isAborted(e)) return
      set({ generating: false, error: (e as Error).message })
      return
    }

    let polls = 0
    let networkErrors = 0
    const MAX_NETWORK_ERRORS = 3
    const poll = async (): Promise<void> => {
      polls++
      if (polls > GENERATION_MAX_POLLS) {
        set({ generating: false, error: 'Generation timed out' })
        return
      }

      let status: Record<string, unknown>
      try {
        status = await api.getGenerationStatus(sessionId)
        networkErrors = 0
      } catch (e) {
        if (isAborted(e)) return
        networkErrors++
        if (networkErrors >= MAX_NETWORK_ERRORS) {
          set({ generating: false, error: (e as Error).message })
          return
        }
        setTimeout(() => { void poll() }, GENERATION_POLL_INTERVAL)
        return
      }

      const st = status.status as string | undefined
      if (st === 'running' || st === 'pending') {
        set({ generationCurrentNode: (status.current_node as string | null) ?? null })
        setTimeout(() => { void poll() }, GENERATION_POLL_INTERVAL)
        return
      }

      if (st === 'all_done') {
        const variants = status.variants as GenerationVariant[] | undefined
        try {
          const resp = await api.getSession(sessionId)
          set((s) => ({
            response: resp,
            messages: [...s.messages, makeBotMsg(resp)],
            generating: false,
            generationCurrentNode: null,
            generationVariants: variants ?? null,
          }))
        } catch (e) {
          if (isAborted(e)) return
          set({ generating: false, error: (e as Error).message })
        }
        return
      }

      // Error or unexpected status — refresh session
      try {
        const resp = await api.getSession(sessionId)
        set((s) => ({
          response: resp,
          messages: [...s.messages, makeBotMsg(resp)],
          generating: false,
          generationCurrentNode: null,
        }))
      } catch (e) {
        if (isAborted(e)) return
        set({ generating: false, generationCurrentNode: null, error: (e as Error).message })
      }
    }

    setTimeout(() => { void poll() }, GENERATION_POLL_INTERVAL)
  },

  /* ── Fetch cached variants (called on resume when state=variant_select but store is empty) ── */
  fetchVariants: async () => {
    const { sessionId } = get()
    if (!sessionId) return
    try {
      const status = await api.getGenerationStatus(sessionId)
      if (status.status === 'all_done') {
        set({ generationVariants: status.variants as GenerationVariant[] })
      }
    } catch {
      /* non-critical — variants stay null, user sees spinner */
    }
  },

  /* ── Select one of the 3 generated variants ── */
  selectVariant: async (index: number) => {
    const { sessionId } = get()
    if (!sessionId) return

    set({ loading: true, error: null })
    try {
      await api.selectVariant(sessionId, index)
      const resp = await api.getSession(sessionId)
      set((s) => ({
        response: resp,
        messages: [...s.messages, makeBotMsg(resp)],
        loading: false,
        generationVariants: null,
      }))
    } catch (e) {
      if (isAborted(e)) return
      set({ loading: false, error: (e as Error).message })
    }
  },

  /* ── Trigger user edit and poll until done ── */
  triggerEdit: async () => {
    const { sessionId, generating } = get()
    if (!sessionId || generating) return

    set({ generating: true, editStopped: false, editInterrupted: false, error: null })
    try {
      await api.startEdit(sessionId)
    } catch (e) {
      if (isAborted(e)) return
      set({ generating: false, error: (e as Error).message })
      return
    }

    pollEditUntilDone(sessionId)
  },

  /* ── Resume edit from interrupt_before checkpoint ── */
  resumeEdit: async () => {
    const { sessionId, editInterrupted } = get()
    if (!sessionId || !editInterrupted) return

    editGeneration++ // cancel any lingering poll
    set({ generating: true, editStopped: false, editInterrupted: false, error: null })
    try {
      await api.resumeEdit(sessionId)
    } catch (e) {
      if (isAborted(e)) return
      set({ generating: false, editStopped: true, editInterrupted: true, error: (e as Error).message })
      return
    }

    pollEditUntilDone(sessionId)
  },

  /* ── Switch to a specific session by ID ── */
  switchSession: async (sessionId: string) => {
    set({ loading: true, error: null })
    try {
      const resp = await api.switchActiveSession(sessionId)
      const initialMsg = makeBotMsg(resp)
      set({
        sessionId: resp.session_id,
        response: resp,
        pendingResume: null,
        messages: [initialMsg],
        loading: false,
        generating: false,
        error: null,
        switchedFromCabinet: true,
      })
    } catch (e) {
      if (isAborted(e)) return
      set({ loading: false, error: (e as Error).message })
    }
  },

  /* ── Fetch current version status (rollback/forward availability) ── */
  fetchVersionStatus: async () => {
    const { sessionId } = get()
    if (!sessionId) return
    try {
      const res = await api.getVersionStatus(sessionId)
      if (res.success) set({ versionStatus: res.data })
    } catch {
      /* non-critical — silently ignore */
    }
  },

  /* ── Rollback site to previous version ── */
  rollbackVersion: async () => {
    const { sessionId, versionLoading, generating } = get()
    if (!sessionId || versionLoading || generating) return
    set({ versionLoading: true })
    try {
      const res = await api.rollbackVersion(sessionId)
      if (res.success) {
        set((s) => ({ siteVersion: s.siteVersion + 1 }))
        await get().fetchVersionStatus()
      }
    } catch {
      /* non-critical */
    } finally {
      set({ versionLoading: false })
    }
  },

  /* ── Forward site to next version (undo rollback) ── */
  forwardVersion: async () => {
    const { sessionId, versionLoading, generating } = get()
    if (!sessionId || versionLoading || generating) return
    set({ versionLoading: true })
    try {
      const res = await api.forwardVersion(sessionId)
      if (res.success) {
        set((s) => ({ siteVersion: s.siteVersion + 1 }))
        await get().fetchVersionStatus()
      }
    } catch {
      /* non-critical */
    } finally {
      set({ versionLoading: false })
    }
  },

  /* ── Cancel ongoing edit ── */
  cancelEdit: () => {
    // Don't increment editGeneration — poll must keep running to detect interrupted/error status
    set({ generating: false, editStopped: true, editInterrupted: false, editClarificationPending: null, error: null })
    // Signal LangGraph to stop — if the run reaches interrupt_before before stopping, poll will
    // see interrupted and activate "Продолжить"; if it stops before, poll will see error and clear
    const sessionId = get().sessionId
    if (sessionId) {
      void api.cancelEdit(sessionId).catch(() => {})
    }
  },

  cancelGeneration: async () => {
    const { sessionId } = get()
    if (!sessionId) return
    set({ generating: false, generationCurrentNode: null, error: null })
    try {
      await api.cancelGeneration(sessionId)
      // Go back to generate_mode so the user can start fresh
      const resp = await api.gotoState(sessionId, 'generate_mode')
      set((s) => ({
        response: resp,
        messages: [...s.messages, makeBotMsg(resp)],
      }))
    } catch {
      /* non-critical — user can still navigate manually */
    }
  },

  /* ── Reset to initial blank state ── */
  resetSession: () => {
    set({
      sessionId: null,
      response: null,
      pendingResume: null,
      messages: [],
      loading: false,
      error: null,
      generating: false,
      switchedFromCabinet: false,
      editClarificationPending: null,
      editStopped: false,
      editInterrupted: false,
      versionStatus: null,
      versionLoading: false,
      siteVersion: 0,
      generationVariants: null,
    })
  },
  }); })
