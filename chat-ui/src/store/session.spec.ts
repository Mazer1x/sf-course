import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import { useSessionStore } from './session'
import * as api from '../api/client'

vi.mock('../api/client')

const MOCK_RESPONSE = {
  session_id: 'test-123',
  state: 'company_name',
  stage: 'strategy',
  progress: 10,
  can_go_back: true,
  question: { text: 'Как называется компания?', step_type: 'text', input_enabled: true, buttons: [] },
  answers: {},
  summary: [],
}

const WELCOME_RESPONSE = {
  ...MOCK_RESPONSE,
  state: 'welcome',
  can_go_back: false,
  question: { text: 'Добро пожаловать', step_type: 'text', input_enabled: false, buttons: [{ text: 'Начать', action: 'next' }] },
}

function resetStore() {
  useSessionStore.setState({
    sessionId: null,
    response: null,
    messages: [],
    loading: false,
    error: null,
  })
}

beforeEach(() => {
  resetStore()
  vi.clearAllMocks()
})

afterEach(() => {
  vi.restoreAllMocks()
})

describe('Session Store', () => {
  describe('createSession', () => {
    it('should set session data on success', async () => {
      vi.mocked(api.createSession).mockResolvedValue(WELCOME_RESPONSE)

      await useSessionStore.getState().createSession()

      const state = useSessionStore.getState()
      expect(state.sessionId).toBe('test-123')
      expect(state.response).toEqual(WELCOME_RESPONSE)
      expect(state.loading).toBe(false)
      expect(state.messages).toHaveLength(0)
    })

    it('should add bot message when resuming non-welcome state', async () => {
      vi.mocked(api.createSession).mockResolvedValue(MOCK_RESPONSE)

      await useSessionStore.getState().createSession()

      const state = useSessionStore.getState()
      expect(state.messages).toHaveLength(1)
      expect(state.messages[0].role).toBe('bot')
    })

    it('should handle errors', async () => {
      vi.mocked(api.createSession).mockRejectedValue(new Error('Network fail'))

      await useSessionStore.getState().createSession()

      const state = useSessionStore.getState()
      expect(state.error).toBe('Network fail')
      expect(state.loading).toBe(false)
    })
  })

  describe('submitText', () => {
    it('should add user and bot messages on success', async () => {
      useSessionStore.setState({
        sessionId: 'test-123',
        response: MOCK_RESPONSE,
      })
      vi.mocked(api.submitAnswer).mockResolvedValue({
        ...MOCK_RESPONSE,
        state: 'next_step',
        question: { text: 'Следующий вопрос', step_type: 'text', input_enabled: true, buttons: [] },
      })

      await useSessionStore.getState().submitText('Моя компания')

      const state = useSessionStore.getState()
      expect(state.messages).toHaveLength(2)
      expect(state.messages[0].role).toBe('user')
      expect(state.messages[0].text).toBe('Моя компания')
      expect(state.messages[1].role).toBe('bot')
    })

    it('should not submit when loading', async () => {
      useSessionStore.setState({
        sessionId: 'test-123',
        response: MOCK_RESPONSE,
        loading: true,
      })

      await useSessionStore.getState().submitText('test')

      expect(api.submitAnswer).not.toHaveBeenCalled()
    })

    it('should not submit without session', async () => {
      await useSessionStore.getState().submitText('test')

      expect(api.submitAnswer).not.toHaveBeenCalled()
    })
  })

  describe('submitButton', () => {
    it('should add user message for non-toggle buttons', async () => {
      const resp = {
        ...MOCK_RESPONSE,
        question: {
          text: 'Выберите',
          step_type: 'single_select',
          input_enabled: false,
          buttons: [{ text: 'Да', action: 'next' }, { text: 'Нет', action: 'next' }],
        },
      }
      useSessionStore.setState({ sessionId: 'test-123', response: resp })
      vi.mocked(api.submitAnswer).mockResolvedValue(MOCK_RESPONSE)

      await useSessionStore.getState().submitButton(0)

      const state = useSessionStore.getState()
      const userMsgs = state.messages.filter(m => m.role === 'user')
      expect(userMsgs).toHaveLength(1)
      expect(userMsgs[0].text).toBe('Да')
    })

    it('should update last bot message for toggle buttons', async () => {
      const toggleResp = {
        ...MOCK_RESPONSE,
        question: {
          text: 'Выберите несколько',
          step_type: 'multi_select',
          input_enabled: false,
          buttons: [{ text: 'A', action: 'toggle' }, { text: 'Далее', action: 'next' }],
        },
      }
      useSessionStore.setState({
        sessionId: 'test-123',
        response: toggleResp,
        messages: [{
          id: 'bot1',
          role: 'bot',
          text: 'Выберите несколько',
          state: 'company_name',
          question: toggleResp.question,
          sessionResponse: toggleResp,
        }],
      })

      const updatedResp = {
        ...toggleResp,
        question: {
          ...toggleResp.question,
          buttons: [{ text: 'A ✓', action: 'toggle' }, { text: 'Далее', action: 'next' }],
        },
      }
      vi.mocked(api.submitAnswer).mockResolvedValue(updatedResp)

      await useSessionStore.getState().submitButton(0)

      const state = useSessionStore.getState()
      expect(state.messages).toHaveLength(1)
      expect(state.messages[0].question?.buttons[0].text).toBe('A ✓')
    })
  })

  describe('Race condition prevention', () => {
    it('should block duplicate submits while loading', async () => {
      useSessionStore.setState({
        sessionId: 'test-123',
        response: MOCK_RESPONSE,
        loading: false,
      })

      let resolveFirst: (v: typeof MOCK_RESPONSE) => void
      vi.mocked(api.submitAnswer).mockImplementationOnce(
        () => new Promise(r => { resolveFirst = r as typeof resolveFirst }),
      )

      const first = useSessionStore.getState().submitText('first')

      await useSessionStore.getState().submitText('second')

      expect(api.submitAnswer).toHaveBeenCalledTimes(1)

      resolveFirst!({ ...MOCK_RESPONSE, state: 'next' })
      await first
    })
  })

  describe('goBack', () => {
    it('should pop user + bot messages', async () => {
      const backResp = {
        ...MOCK_RESPONSE,
        state: 'previous',
        question: { text: 'Предыдущий вопрос', step_type: 'text', input_enabled: true, buttons: [] },
      }
      useSessionStore.setState({
        sessionId: 'test-123',
        response: MOCK_RESPONSE,
        messages: [
          { id: 'b1', role: 'bot', text: 'Предыдущий', state: 'prev', question: backResp.question, sessionResponse: backResp },
          { id: 'u1', role: 'user', text: 'Ответ', state: 'prev' },
          { id: 'b2', role: 'bot', text: 'Текущий', state: 'company_name', question: MOCK_RESPONSE.question, sessionResponse: MOCK_RESPONSE },
        ],
      })
      vi.mocked(api.goBack).mockResolvedValue(backResp)

      await useSessionStore.getState().goBack()

      const state = useSessionStore.getState()
      expect(state.messages).toHaveLength(1)
      expect(state.messages[0].text).toBe('Предыдущий вопрос')
    })
  })
})
