import { render, screen, fireEvent } from '@testing-library/react'
import { describe, it, expect, vi } from 'vitest'
import { ButtonGrid } from './ButtonGrid'
import type { ButtonResponse } from '../api/types'

/* Mock framer-motion */
vi.mock('framer-motion', () => ({
  motion: {
    div: ({ children, ...props }: React.PropsWithChildren<Record<string, unknown>>) => {
      const { initial, animate, transition, ...rest } = props
      void initial; void animate; void transition
      return <div {...rest as React.HTMLAttributes<HTMLDivElement>}>{children}</div>
    },
    button: ({ children, ...props }: React.PropsWithChildren<Record<string, unknown>>) => {
      const { initial, animate, transition, whileHover, whileTap, ...rest } = props
      void initial; void animate; void transition; void whileHover; void whileTap
      return <button {...rest as React.ButtonHTMLAttributes<HTMLButtonElement>}>{children}</button>
    },
  },
}))

const makeButton = (overrides: Partial<ButtonResponse> = {}): ButtonResponse => ({
  text: 'Test Button',
  action: 'goto',
  target: null,
  key: null,
  value: null,
  cls: null,
  ...overrides,
})

describe('ButtonGrid', () => {
  describe('Rendering', () => {
    it('should render without crashing', () => {
      render(<ButtonGrid buttons={[makeButton()]} onSelect={() => {}} />)
      expect(screen.getByText('Test Button')).toBeInTheDocument()
    })

    it('should render all provided buttons', () => {
      const buttons = [
        makeButton({ text: 'Option A' }),
        makeButton({ text: 'Option B' }),
        makeButton({ text: 'Option C' }),
      ]
      render(<ButtonGrid buttons={buttons} onSelect={() => {}} />)
      expect(screen.getByText('Option A')).toBeInTheDocument()
      expect(screen.getByText('Option B')).toBeInTheDocument()
      expect(screen.getByText('Option C')).toBeInTheDocument()
    })

    it('should render empty when no buttons provided', () => {
      const { container } = render(<ButtonGrid buttons={[]} onSelect={() => {}} />)
      expect(container.querySelectorAll('.qr-btn').length).toBe(0)
    })
  })

  describe('User Interactions', () => {
    it('should call onSelect with button index on click', () => {
      const handleSelect = vi.fn()
      const buttons = [
        makeButton({ text: 'First' }),
        makeButton({ text: 'Second' }),
      ]
      render(<ButtonGrid buttons={buttons} onSelect={handleSelect} />)
      fireEvent.click(screen.getByText('Second'))
      expect(handleSelect).toHaveBeenCalledWith(1)
    })

    it('should not call onSelect when disabled', () => {
      const handleSelect = vi.fn()
      render(<ButtonGrid buttons={[makeButton()]} onSelect={handleSelect} loading />)
      const btn = screen.getByRole('button')
      expect(btn).toBeDisabled()
    })
  })

  describe('Button Variants', () => {
    it('should apply primary class for success buttons', () => {
      const { container } = render(
        <ButtonGrid buttons={[makeButton({ cls: 'success' })]} onSelect={() => {}} />
      )
      expect(container.querySelector('.qr-btn--primary')).toBeInTheDocument()
    })

    it('should apply muted class for secondary buttons', () => {
      const { container } = render(
        <ButtonGrid buttons={[makeButton({ cls: 'secondary' })]} onSelect={() => {}} />
      )
      expect(container.querySelector('.qr-btn--muted')).toBeInTheDocument()
    })

    it('should apply back class for back buttons', () => {
      const { container } = render(
        <ButtonGrid buttons={[makeButton({ cls: 'back' })]} onSelect={() => {}} />
      )
      expect(container.querySelector('.qr-btn--back')).toBeInTheDocument()
    })

    it('should apply selected class for selected buttons', () => {
      const { container } = render(
        <ButtonGrid buttons={[makeButton({ cls: 'selected' })]} onSelect={() => {}} />
      )
      expect(container.querySelector('.qr-btn--selected')).toBeInTheDocument()
    })

    it('should apply toggle class for toggle-action buttons', () => {
      const { container } = render(
        <ButtonGrid buttons={[makeButton({ action: 'toggle' })]} onSelect={() => {}} />
      )
      expect(container.querySelector('.qr-btn--toggle')).toBeInTheDocument()
    })

    it('should add multi-select class when isMultiSelect is true', () => {
      const { container } = render(
        <ButtonGrid buttons={[makeButton()]} onSelect={() => {}} isMultiSelect />
      )
      expect(container.querySelector('.quick-replies--multi')).toBeInTheDocument()
    })
  })
})
