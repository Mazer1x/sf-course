/**
 * Fetch wrapper that transparently refreshes the access_token on 401.
 *
 * - Intercepts 401 responses
 * - Calls POST /api/v1/auth/refresh once (mutex prevents concurrent refresh storms)
 * - Retries the original request
 * - On refresh failure, dispatches 'auth:session-expired' and throws
 *
 * Auth endpoints (login, register, refresh) are excluded from retry to
 * prevent infinite loops.
 */

const REFRESH_URL = '/api/v1/auth/refresh'
const SKIP_REFRESH_PATHS = ['/auth/login', '/auth/register', '/auth/refresh', '/auth/logout']

let refreshPromise: Promise<boolean> | null = null

async function doRefresh(): Promise<boolean> {
  try {
    const res = await fetch(REFRESH_URL, {
      method: 'POST',
      credentials: 'include',
    })
    return res.ok
  } catch {
    return false
  }
}

function shouldSkipRefresh(url: string): boolean {
  return SKIP_REFRESH_PATHS.some((p) => url.includes(p))
}

export async function fetchWithRefresh(
  url: string,
  options: RequestInit = {},
): Promise<Response> {
  const opts: RequestInit = { credentials: 'include', ...options }

  const res = await fetch(url, opts)

  if (res.status !== 401 || shouldSkipRefresh(url)) {
    return res
  }

  // 401 — attempt token refresh (shared mutex across concurrent calls)
  if (!refreshPromise) {
    refreshPromise = doRefresh().finally(() => {
      refreshPromise = null
    })
  }

  const refreshed = await refreshPromise

  if (!refreshed) {
    window.dispatchEvent(new CustomEvent('auth:session-expired'))
    return res
  }

  // Retry original request once with fresh token
  return fetch(url, opts)
}
