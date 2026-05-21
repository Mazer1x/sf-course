import { create } from 'zustand'
import type { CabinetSession } from '../api/cabinet.types'
import { fetchSessions } from '../api/cabinet'

interface CabinetState {
  sessions: CabinetSession[]
  loading: boolean
  error: string | null

  loadSessions: () => Promise<void>
}

export const useCabinetStore = create<CabinetState>((set) => ({
  sessions: [],
  loading: false,
  error: null,

  loadSessions: async () => {
    set({ loading: true, error: null })
    try {
      const sessions = await fetchSessions()
      set({ sessions, loading: false })
    } catch (err) {
      set({
        loading: false,
        error: err instanceof Error ? err.message : 'Не удалось загрузить сессии',
      })
    }
  },
}))
