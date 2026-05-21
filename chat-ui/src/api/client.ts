import type { SessionStateResponse, ErrorResponse, UploadFileResponse, VersionStatusResponse, VersionActionResponse } from './types'
import { fetchWithRefresh } from './fetchWithRefresh'

const API_BASE = '/api/v1/survey'
const GENERATE_API_BASE = '/api/v1/generate'
const FILES_API_BASE = '/api/v1/files'
const VERSIONING_API_BASE = '/api/v1/versioning'
const REQUEST_TIMEOUT = 30_000
const VERSION_REQUEST_TIMEOUT = 320_000
const UPLOAD_STUB_ENABLED = import.meta.env.VITE_UPLOAD_STUB === 'true'

class ApiError extends Error {
  status: number
  body: ErrorResponse | null

  constructor(status: number, body: ErrorResponse | null) {
    super(body?.message ?? `HTTP ${status}`)
    this.status = status
    this.body = body
  }
}

async function request<T>(
  path: string,
  options: RequestInit = {},
  signal?: AbortSignal,
): Promise<T> {
  const controller = new AbortController()
  const combinedSignal = signal
    ? AbortSignal.any([signal, controller.signal])
    : controller.signal

  const timer = setTimeout(() => controller.abort(), REQUEST_TIMEOUT)

  try {
    const res = await fetchWithRefresh(`${API_BASE}${path}`, {
      headers: { 'Content-Type': 'application/json', ...options.headers as Record<string, string> },
      ...options,
      signal: combinedSignal,
    })

    if (!res.ok) {
      let body: ErrorResponse | null = null
      try {
        body = await res.json()
      } catch { /* empty */ }
      throw new ApiError(res.status, body)
    }

    return res.json()
  } finally {
    clearTimeout(timer)
  }
}

/* ── Public API ── */

export async function createSession(
  source = 'web',
  signal?: AbortSignal,
): Promise<SessionStateResponse> {
  return request('/sessions', {
    method: 'POST',
    body: JSON.stringify({ source }),
  }, signal)
}

export async function getActiveSession(
  signal?: AbortSignal,
): Promise<SessionStateResponse> {
  return request('/sessions/active', {}, signal)
}

export async function getSession(
  sessionId: string,
  signal?: AbortSignal,
): Promise<SessionStateResponse> {
  return request(`/sessions/${sessionId}`, {}, signal)
}

export async function switchActiveSession(
  sessionId: string,
  signal?: AbortSignal,
): Promise<SessionStateResponse> {
  return request(`/sessions/${sessionId}/switch`, { method: 'POST' }, signal)
}

export async function submitAnswer(
  sessionId: string,
  payload: { text?: string; button_index?: number; attachments?: Array<{ url: string; type: string; description?: string; width?: number; height?: number }> },
  signal?: AbortSignal,
): Promise<SessionStateResponse> {
  return request(`/sessions/${sessionId}/answer`, {
    method: 'POST',
    body: JSON.stringify(payload),
  }, signal)
}

export async function goBack(
  sessionId: string,
  signal?: AbortSignal,
): Promise<SessionStateResponse> {
  return request(`/sessions/${sessionId}/back`, {
    method: 'POST',
  }, signal)
}

export async function gotoState(
  sessionId: string,
  targetState: string,
  signal?: AbortSignal,
): Promise<SessionStateResponse> {
  return request(`/sessions/${sessionId}/goto`, {
    method: 'POST',
    body: JSON.stringify({ target_state: targetState }),
  }, signal)
}

export async function forwardSession(
  sessionId: string,
): Promise<Record<string, unknown>> {
  return request(`/sessions/${sessionId}/forward`, {
    method: 'POST',
  })
}

export async function startGeneration(
  sessionId: string,
  signal?: AbortSignal,
): Promise<Record<string, unknown>> {
  return request(`/sessions/${sessionId}/generate`, {
    method: 'POST',
  }, signal)
}

export async function getGenerationStatus(
  sessionId: string,
  signal?: AbortSignal,
): Promise<Record<string, unknown>> {
  return request(`/sessions/${sessionId}/generate-status`, {}, signal)
}

export async function startEdit(
  sessionId: string,
  signal?: AbortSignal,
): Promise<Record<string, unknown>> {
  return request(`/sessions/${sessionId}/start-edit`, { method: 'POST' }, signal)
}

export async function cancelEdit(
  sessionId: string,
  signal?: AbortSignal,
): Promise<Record<string, unknown>> {
  return request(`/sessions/${sessionId}/cancel-edit`, { method: 'POST' }, signal)
}

export async function resumeEdit(
  sessionId: string,
  signal?: AbortSignal,
): Promise<Record<string, unknown>> {
  return request(`/sessions/${sessionId}/resume-edit`, { method: 'POST' }, signal)
}

export async function submitEditClarification(
  sessionId: string,
  clarificationText: string,
  signal?: AbortSignal,
): Promise<Record<string, unknown>> {
  return request(`/sessions/${sessionId}/submit-edit-clarification`, {
    method: 'POST',
    body: JSON.stringify({ clarification_text: clarificationText }),
  }, signal)
}

export async function getEditStatus(
  sessionId: string,
  signal?: AbortSignal,
): Promise<Record<string, unknown>> {
  return request(`/sessions/${sessionId}/edit-status`, {}, signal)
}

export async function cancelGeneration(
  sessionId: string,
  signal?: AbortSignal,
): Promise<Record<string, unknown>> {
  return request(`/sessions/${sessionId}/cancel-generation`, { method: 'POST' }, signal)
}

export async function selectVariant(
  sessionId: string,
  variantIndex: number,
  signal?: AbortSignal,
): Promise<Record<string, unknown>> {
  return request(`/sessions/${sessionId}/select-variant`, {
    method: 'POST',
    body: JSON.stringify({ variant_index: variantIndex }),
  }, signal)
}

export async function uploadFile(
  file: File,
  fileKey: string,
  signal?: AbortSignal,
): Promise<UploadFileResponse> {
  const controller = new AbortController()
  const combinedSignal = signal
    ? AbortSignal.any([signal, controller.signal])
    : controller.signal
  const timer = setTimeout(() => controller.abort(), REQUEST_TIMEOUT)

  try {
    const formData = new FormData()
    formData.append('file', file)
    formData.append('file_key', fileKey)

    const res = await fetchWithRefresh(`${FILES_API_BASE}/upload`, {
      method: 'POST',
      body: formData,
      signal: combinedSignal,
    })

    if (!res.ok) {
      let body: ErrorResponse | null = null
      try { body = await res.json() } catch { /* empty */ }
      throw new ApiError(res.status, body)
    }

    return res.json()
  } finally {
    clearTimeout(timer)
  }
}

/* ── Versioning API ── */

async function versionRequest<T>(path: string, timeout = VERSION_REQUEST_TIMEOUT): Promise<T> {
  const controller = new AbortController()
  const timer = setTimeout(() => controller.abort(), timeout)

  try {
    const res = await fetchWithRefresh(`${VERSIONING_API_BASE}${path}`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      signal: controller.signal,
    })

    if (!res.ok) {
      let body: ErrorResponse | null = null
      try { body = await res.json() } catch { /* empty */ }
      throw new ApiError(res.status, body)
    }

    return res.json()
  } finally {
    clearTimeout(timer)
  }
}

export async function getVersionStatus(sessionId: string): Promise<VersionStatusResponse> {
  return versionRequest(`/sessions/${sessionId}/status`, REQUEST_TIMEOUT)
}

export async function rollbackVersion(sessionId: string): Promise<VersionActionResponse> {
  return versionRequest(`/sessions/${sessionId}/rollback`)
}

export async function forwardVersion(sessionId: string): Promise<VersionActionResponse> {
  return versionRequest(`/sessions/${sessionId}/forward`)
}

export { ApiError }
