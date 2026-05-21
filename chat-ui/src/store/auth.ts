import { create } from 'zustand'
import type { UserResponse } from '../api/types'
import { fetchWithRefresh } from '../api/fetchWithRefresh'

const AUTH_API = '/api/v1/auth'

async function authRequest<T>(path: string, options: RequestInit = {}): Promise<T> {
  const res = await fetchWithRefresh(`${AUTH_API}${path}`, {
    headers: { 'Content-Type': 'application/json', ...(options.headers as Record<string, string>) },
    credentials: 'include',
    ...options,
  })
  if (!res.ok) {
    let message = `HTTP ${res.status}`
    try {
      const body = await res.json()
      message = body.detail ?? message
    } catch {
      // ignore
    }
    throw new Error(message)
  }
  return res.json() as Promise<T>
}

interface AuthState {
  user: UserResponse | null
  isAuthenticated: boolean
  loading: boolean
  error: string | null
  resetSuccess: boolean
  forgotSuccess: boolean

  checkAuth: () => Promise<void>
  login: (email: string, password: string) => Promise<void>
  register: (email: string, password: string) => Promise<void>
  logout: () => Promise<void>
  clearError: () => void
  forgotPassword: (email: string) => Promise<void>
  resetPassword: (token: string, newPassword: string) => Promise<void>
  clearResetSuccess: () => void
}

export const useAuthStore = create<AuthState>((set) => ({
  user: null,
  isAuthenticated: false,
  loading: false,
  error: null,
  resetSuccess: false,
  forgotSuccess: false,

  checkAuth: async () => {
    set({ loading: true, error: null })
    try {
      const user = await authRequest<UserResponse>('/me')
      set({ user, isAuthenticated: true, loading: false })
    } catch {
      set({ user: null, isAuthenticated: false, loading: false })
    }
  },

  login: async (email: string, password: string) => {
    set({ loading: true, error: null })
    try {
      const user = await authRequest<UserResponse>('/login', {
        method: 'POST',
        body: JSON.stringify({ email, password }),
      })
      set({ user, isAuthenticated: true, loading: false })
    } catch (err) {
      set({ loading: false, error: err instanceof Error ? err.message : 'Ошибка входа' })
      throw err
    }
  },

  register: async (email: string, password: string) => {
    set({ loading: true, error: null })
    try {
      const user = await authRequest<UserResponse>('/register', {
        method: 'POST',
        body: JSON.stringify({ email, password }),
      })
      set({ user, isAuthenticated: true, loading: false })
    } catch (err) {
      set({ loading: false, error: err instanceof Error ? err.message : 'Ошибка регистрации' })
      throw err
    }
  },

  logout: async () => {
    await fetch(`${AUTH_API}/logout`, { method: 'POST', credentials: 'include' })
    set({ user: null, isAuthenticated: false })
  },

  clearError: () => set({ error: null }),

  forgotPassword: async (email: string) => {
    set({ loading: true, error: null, forgotSuccess: false })
    try {
      await authRequest<void>('/forgot-password', {
        method: 'POST',
        body: JSON.stringify({ email }),
      })
      set({ loading: false, forgotSuccess: true })
    } catch (err) {
      set({ loading: false, error: err instanceof Error ? err.message : 'Ошибка' })
      throw err
    }
  },

  resetPassword: async (token: string, newPassword: string) => {
    set({ loading: true, error: null, resetSuccess: false })
    try {
      await authRequest<void>('/reset-password', {
        method: 'POST',
        body: JSON.stringify({ token, new_password: newPassword }),
      })
      set({ loading: false, resetSuccess: true })
    } catch (err) {
      set({
        loading: false,
        error: err instanceof Error ? err.message : 'Ошибка сброса пароля',
      })
      throw err
    }
  },

  clearResetSuccess: () => set({ resetSuccess: false }),
}))
