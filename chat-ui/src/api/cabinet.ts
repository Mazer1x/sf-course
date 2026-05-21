import type { CabinetSession } from './cabinet.types'
import { fetchWithRefresh } from './fetchWithRefresh'

const CABINET_API = '/api/v1/cabinet'

export async function fetchSessions(): Promise<CabinetSession[]> {
  const res = await fetchWithRefresh(`${CABINET_API}/sessions`, {
    headers: { 'Content-Type': 'application/json' },
  })
  if (!res.ok) {
    let message = `HTTP ${res.status}`
    try {
      const body = await res.json()
      message = (body as { detail?: string }).detail ?? message
    } catch {
      // ignore parse errors
    }
    throw new Error(message)
  }
  return res.json() as Promise<CabinetSession[]>
}
