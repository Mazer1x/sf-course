import { render, screen, fireEvent } from '@testing-library/react'
import { describe, it, expect, vi } from 'vitest'
import { InputBar } from './InputBar'

/* Mock framer-motion */
vi.mock('framer-motion', () => ({
  motion: {
    div: ({ children, ...props }: React.PropsWithChildren<Record<string, unknown>>) => {
      const { initial, animate, transition, ...rest } = props
      void initial; void animate; void transition
      return <div {...rest as React.HTMLAttributes<HTMLDivElement>}>{children}</div>
    },
  },
}))

describe('InputBar', () => {
  const defaultProps = {
    hint: 'Ваш ответ...',
    onSubmit: vi.fn(),
  }

  describe('Rendering', () => {
    it('should render without crashing', () => {
      render(<InputBar {...defaultProps} />)
      expect(screen.getByPlaceholderText('Ваш ответ...')).toBeInTheDocument()
    })

    it('should render send button', () => {
      render(<InputBar {...defaultProps} />)
      expect(screen.getByRole('button', { name: /отправить/i })).toBeInTheDocument()
    })

    it('should use custom hint as placeholder', () => {
      render(<InputBar hint="Введите email" onSubmit={() => {}} />)
      expect(screen.getByPlaceholderText('Введите email')).toBeInTheDocument()
    })

    it('should use default placeholder when hint is empty', () => {
      render(<InputBar hint="" onSubmit={() => {}} />)
      expect(screen.getByPlaceholderText('Ваш ответ...')).toBeInTheDocument()
    })
  })

  describe('User Interactions', () => {
    it('should call onSubmit with trimmed text on Enter', () => {
      const handleSubmit = vi.fn()
      render(<InputBar hint="" onSubmit={handleSubmit} />)
      const input = screen.getByPlaceholderText('Ваш ответ...')
      fireEvent.change(input, { target: { value: '  Hello World  ' } })
      fireEvent.keyDown(input, { key: 'Enter' })
      expect(handleSubmit).toHaveBeenCalledWith('Hello World')
    })

    it('should call onSubmit when send button is clicked', () => {
      const handleSubmit = vi.fn()
      render(<InputBar hint="" onSubmit={handleSubmit} />)
      const input = screen.getByPlaceholderText('Ваш ответ...')
      fireEvent.change(input, { target: { value: 'Test' } })
      fireEvent.click(screen.getByRole('button', { name: /отправить/i }))
      expect(handleSubmit).toHaveBeenCalledWith('Test')
    })

    it('should clear input after submit', () => {
      render(<InputBar hint="" onSubmit={() => {}} />)
      const input = screen.getByPlaceholderText('Ваш ответ...') as HTMLInputElement
      fireEvent.change(input, { target: { value: 'Test' } })
      fireEvent.keyDown(input, { key: 'Enter' })
      expect(input.value).toBe('')
    })

    it('should not submit empty text', () => {
      const handleSubmit = vi.fn()
      render(<InputBar hint="" onSubmit={handleSubmit} />)
      const input = screen.getByPlaceholderText('Ваш ответ...')
      fireEvent.keyDown(input, { key: 'Enter' })
      expect(handleSubmit).not.toHaveBeenCalled()
    })

    it('should not submit whitespace-only text', () => {
      const handleSubmit = vi.fn()
      render(<InputBar hint="" onSubmit={handleSubmit} />)
      const input = screen.getByPlaceholderText('Ваш ответ...')
      fireEvent.change(input, { target: { value: '   ' } })
      fireEvent.keyDown(input, { key: 'Enter' })
      expect(handleSubmit).not.toHaveBeenCalled()
    })
  })

  describe('Loading State', () => {
    it('should disable input when loading', () => {
      render(<InputBar hint="" onSubmit={() => {}} loading />)
      expect(screen.getByPlaceholderText('Ваш ответ...')).toBeDisabled()
    })

    it('should disable send button when loading', () => {
      render(<InputBar hint="" onSubmit={() => {}} loading />)
      expect(screen.getByRole('button', { name: /отправить/i })).toBeDisabled()
    })

    it('should show spinner when loading', () => {
      const { container } = render(<InputBar hint="" onSubmit={() => {}} loading />)
      expect(container.querySelector('.chat-input__spinner')).toBeInTheDocument()
    })
  })

  describe('Validation', () => {
    it('should apply valid class for valid email', () => {
      const { container } = render(
        <InputBar hint="" onSubmit={() => {}} validationType="email" />
      )
      const input = screen.getByPlaceholderText('Ваш ответ...')
      fireEvent.change(input, { target: { value: 'test@example.com' } })
      expect(container.querySelector('.chat-input--valid')).toBeInTheDocument()
    })

    it('should apply invalid class for invalid email', () => {
      const { container } = render(
        <InputBar hint="" onSubmit={() => {}} validationType="email" />
      )
      const input = screen.getByPlaceholderText('Ваш ответ...')
      fireEvent.change(input, { target: { value: 'notanemail' } })
      expect(container.querySelector('.chat-input--invalid')).toBeInTheDocument()
    })

    it('should not show validation class when input is empty', () => {
      const { container } = render(
        <InputBar hint="" onSubmit={() => {}} validationType="email" />
      )
      expect(container.querySelector('.chat-input--valid')).not.toBeInTheDocument()
      expect(container.querySelector('.chat-input--invalid')).not.toBeInTheDocument()
    })

    it('should validate phone numbers', () => {
      const { container } = render(
        <InputBar hint="" onSubmit={() => {}} validationType="phone" />
      )
      const input = screen.getByPlaceholderText('Ваш ответ...')
      fireEvent.change(input, { target: { value: '+79001234567' } })
      expect(container.querySelector('.chat-input--valid')).toBeInTheDocument()
    })

    it('should validate INN (10 digits)', () => {
      const { container } = render(
        <InputBar hint="" onSubmit={() => {}} validationType="inn" />
      )
      const input = screen.getByPlaceholderText('Ваш ответ...')
      fireEvent.change(input, { target: { value: '1234567890' } })
      expect(container.querySelector('.chat-input--valid')).toBeInTheDocument()
    })
  })

  describe('Edge Cases', () => {
    it('should disable send button when input is empty', () => {
      render(<InputBar hint="" onSubmit={() => {}} />)
      expect(screen.getByRole('button', { name: /отправить/i })).toBeDisabled()
    })

    it('should not submit on Shift+Enter', () => {
      const handleSubmit = vi.fn()
      render(<InputBar hint="" onSubmit={handleSubmit} />)
      const input = screen.getByPlaceholderText('Ваш ответ...')
      fireEvent.change(input, { target: { value: 'Test' } })
      fireEvent.keyDown(input, { key: 'Enter', shiftKey: true })
      expect(handleSubmit).not.toHaveBeenCalled()
    })
  })
})
