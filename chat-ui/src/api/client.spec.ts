import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import { createSession, getSession, submitAnswer, goBack, gotoState, ApiError } from './client'

const MOCK_RESPONSE = {
  session_id: 'test-123',
  state: 'welcome',
  stage: 'strategy',
  progress: 0,
  can_go_back: false,
  question: { text: 'Привет', step_type: 'text', input_enabled: true, buttons: [] },
  answers: {},
  summary: [],
}

const _global = globalThis as unknown as { fetch: ReturnType<typeof vi.fn> }

beforeEach(() => {
  vi.useFakeTimers()
  _global.fetch = vi.fn()
})

afterEach(() => {
  vi.useRealTimers()
  vi.restoreAllMocks()
})

function mockFetchOk(data: unknown) {
  _global.fetch.mockResolvedValue({
    ok: true,
    json: () => Promise.resolve(data),
  })
}

function mockFetchError(status: number, body: unknown = null) {
  _global.fetch.mockResolvedValue({
    ok: false,
    status,
    json: () => (body ? Promise.resolve(body) : Promise.reject()),
  })
}

describe('API client', () => {
  describe('createSession', () => {
    it('should POST to /sessions and return response', async () => {
      mockFetchOk(MOCK_RESPONSE)

      const result = await createSession()
      expect(result).toEqual(MOCK_RESPONSE)
      expect(_global.fetch).toHaveBeenCalledWith(
        '/api/v1/survey/sessions',
        expect.objectContaining({ method: 'POST' }),
      )
    })

    it('should pass source parameter', async () => {
      mockFetchOk(MOCK_RESPONSE)

      await createSession('telegram')
      expect(_global.fetch).toHaveBeenCalledWith(
        '/api/v1/survey/sessions',
        expect.objectContaining({
          body: JSON.stringify({ source: 'telegram' }),
        }),
      )
    })
  })

  describe('getSession', () => {
    it('should GET session by id', async () => {
      mockFetchOk(MOCK_RESPONSE)

      const result = await getSession('test-123')
      expect(result).toEqual(MOCK_RESPONSE)
      expect(_global.fetch).toHaveBeenCalledWith(
        '/api/v1/survey/sessions/test-123',
        expect.objectContaining({ headers: expect.any(Object) }),
      )
    })
  })

  describe('submitAnswer', () => {
    it('should POST text answer', async () => {
      mockFetchOk(MOCK_RESPONSE)

      await submitAnswer('s1', { text: 'hello' })
      expect(_global.fetch).toHaveBeenCalledWith(
        '/api/v1/survey/sessions/s1/answer',
        expect.objectContaining({
          method: 'POST',
          body: JSON.stringify({ text: 'hello' }),
        }),
      )
    })

    it('should POST button_index', async () => {
      mockFetchOk(MOCK_RESPONSE)

      await submitAnswer('s1', { button_index: 2 })
      expect(_global.fetch).toHaveBeenCalledWith(
        '/api/v1/survey/sessions/s1/answer',
        expect.objectContaining({
          body: JSON.stringify({ button_index: 2 }),
        }),
      )
    })
  })

  describe('goBack', () => {
    it('should POST to /back', async () => {
      mockFetchOk(MOCK_RESPONSE)

      await goBack('s1')
      expect(_global.fetch).toHaveBeenCalledWith(
        '/api/v1/survey/sessions/s1/back',
        expect.objectContaining({ method: 'POST' }),
      )
    })
  })

  describe('gotoState', () => {
    it('should POST target_state', async () => {
      mockFetchOk(MOCK_RESPONSE)

      await gotoState('s1', 'done')
      expect(_global.fetch).toHaveBeenCalledWith(
        '/api/v1/survey/sessions/s1/goto',
        expect.objectContaining({
          method: 'POST',
          body: JSON.stringify({ target_state: 'done' }),
        }),
      )
    })
  })

  describe('Error handling', () => {
    it('should throw ApiError on non-ok response', async () => {
      mockFetchError(422, { message: 'Validation failed' })

      await expect(createSession()).rejects.toThrow(ApiError)
      try {
        await createSession()
      } catch (e) {
        expect((e as ApiError).status).toBe(422)
        expect((e as ApiError).message).toBe('Validation failed')
      }
    })

    it('should handle response without json body', async () => {
      mockFetchError(500)

      await expect(createSession()).rejects.toThrow('HTTP 500')
    })
  })

  describe('AbortController', () => {
    it('should pass abort signal to fetch', async () => {
      mockFetchOk(MOCK_RESPONSE)
      const controller = new AbortController()

      await createSession('web', controller.signal)
      expect(_global.fetch).toHaveBeenCalledWith(
        expect.any(String),
        expect.objectContaining({ signal: expect.any(AbortSignal) }),
      )
    })

    it('should throw on aborted request', async () => {
      _global.fetch.mockImplementation(
        (_url: string, opts: RequestInit) => {
          return new Promise((_resolve, reject) => {
            opts.signal?.addEventListener('abort', () => {
              reject(new DOMException('Aborted', 'AbortError'))
            })
          })
        },
      )

      const controller = new AbortController()
      const promise = createSession('web', controller.signal)
      controller.abort()

      await expect(promise).rejects.toThrow()
    })
  })
})
