import { render, screen } from '@testing-library/react'
import { describe, it, expect, vi } from 'vitest'
import { InfoPanel } from './InfoPanel'
import type { SessionStateResponse } from '../api/types'

/* Mock framer-motion to avoid animation issues in tests */
vi.mock('framer-motion', () => ({
  motion: {
    div: ({ children, layout: _layout, ...props }: React.HTMLAttributes<HTMLDivElement> & { layout?: boolean }) => (
      <div {...props}>{children}</div>
    ),
  },
  AnimatePresence: ({ children }: { children: React.ReactNode }) => <>{children}</>,
}))

function makeResponse(
  overrides: Partial<SessionStateResponse> = {},
): SessionStateResponse {
  return {
    session_id: 'test-123',
    state: 'brand_name',
    stage: 'strategy',
    progress: 20,
    question: {
      text: 'Как называется ваш бренд?',
      input_enabled: true,
      buttons: [],
    },
    can_go_back: false,
    answers: {},
    ...overrides,
  }
}

describe('InfoPanel', () => {
  describe('Rendering', () => {
    it('should render without crashing', () => {
      render(<InfoPanel response={makeResponse()} />)
      expect(screen.getByRole('complementary', { name: /собранная информация/i })).toBeInTheDocument()
    })

    it('should display the header title', () => {
      render(<InfoPanel response={makeResponse()} />)
      expect(screen.getByText('Бриф')).toBeInTheDocument()
    })

    it('should display entry count', () => {
      render(<InfoPanel response={makeResponse({ answers: { brand_name: 'Тест' } })} />)
      expect(screen.getByText('1')).toBeInTheDocument()
    })
  })

  describe('Empty state', () => {
    it('should show empty state when no answers', () => {
      render(<InfoPanel response={makeResponse({ answers: {} })} />)
      expect(screen.getByText(/ответы будут появляться/i)).toBeInTheDocument()
    })
  })

  describe('Answers display', () => {
    it('should display answer entries with translated labels', () => {
      render(
        <InfoPanel
          response={makeResponse({
            answers: {
              brand_name: 'Automatoria',
              activity: 'Веб-разработка',
            },
          })}
        />,
      )
      expect(screen.getByText('Бренд')).toBeInTheDocument()
      expect(screen.getByText('Automatoria')).toBeInTheDocument()
      expect(screen.getByText('Деятельность')).toBeInTheDocument()
      expect(screen.getByText('Веб-разработка')).toBeInTheDocument()
    })

    it('should group entries by stage', () => {
      render(
        <InfoPanel
          response={makeResponse({
            answers: {
              brand_name: 'Тест',
              style: 'Минималистичный',
            },
          })}
        />,
      )
      expect(screen.getByText('Стратегия')).toBeInTheDocument()
      expect(screen.getByText('Дизайн')).toBeInTheDocument()
    })

    it('should hide toggle-only keys (cta_telegram etc)', () => {
      render(
        <InfoPanel
          response={makeResponse({
            answers: {
              cta_telegram: '1',
              cta_whatsapp: '0',
              brand_name: 'Test',
            },
          })}
        />,
      )
      expect(screen.getByText('Бренд')).toBeInTheDocument()
      expect(screen.getByText('1')).toBeInTheDocument() // count badge
      expect(screen.queryByText('Telegram')).not.toBeInTheDocument()
    })

    it('should skip empty string answers', () => {
      render(
        <InfoPanel
          response={makeResponse({
            answers: {
              brand_name: 'Valid',
              activity: '',
              audience: '   ',
            },
          })}
        />,
      )
      expect(screen.getByText('Valid')).toBeInTheDocument()
      expect(screen.queryByText('Деятельность')).not.toBeInTheDocument()
      expect(screen.queryByText('Целевая аудитория')).not.toBeInTheDocument()
    })

    it('should fallback to key name for unknown keys', () => {
      render(
        <InfoPanel
          response={makeResponse({
            answers: { unknown_field: 'some value' },
          })}
        />,
      )
      expect(screen.getByText('unknown_field')).toBeInTheDocument()
      expect(screen.getByText('some value')).toBeInTheDocument()
    })
  })

  describe('Summary rows', () => {
    it('should prefer summary over answers when available', () => {
      render(
        <InfoPanel
          response={makeResponse({
            answers: { brand_name: 'From answers' },
            summary: [
              { key: 'brand_name', label: 'Название', value: 'From summary' },
            ],
          })}
        />,
      )
      expect(screen.getByText('Название')).toBeInTheDocument()
      expect(screen.getByText('From summary')).toBeInTheDocument()
      expect(screen.queryByText('From answers')).not.toBeInTheDocument()
    })
  })

  describe('Decorative elements', () => {
    it('should render decorative glow', () => {
      const { container } = render(<InfoPanel response={makeResponse()} />)
      const glow = container.querySelector('.info-panel__glow')
      expect(glow).toBeInTheDocument()
      expect(glow).toHaveAttribute('aria-hidden', 'true')
    })
  })
})
