import { render, screen } from '@testing-library/react'
import { describe, it, expect } from 'vitest'
import { Sidebar } from './Sidebar'

describe('Sidebar', () => {
  const defaultProps = { stage: 'strategy', progress: 45 }

  describe('Rendering', () => {
    it('should render without crashing', () => {
      render(<Sidebar {...defaultProps} />)
      expect(screen.getByRole('complementary')).toBeInTheDocument()
    })

    it('should display the brand logo', () => {
      render(<Sidebar {...defaultProps} />)
      const logo = screen.getByAltText('Automatoria')
      expect(logo).toBeInTheDocument()
      expect(logo).toHaveAttribute('src', expect.stringContaining('logo.png'))
    })

    it('should display the brand name', () => {
      render(<Sidebar {...defaultProps} />)
      expect(screen.getByText('Automatoria')).toBeInTheDocument()
    })
  })

  describe('Props', () => {
    it('should display translated stage label for known stages', () => {
      render(<Sidebar stage="strategy" progress={20} />)
      expect(screen.getByText('Стратегия')).toBeInTheDocument()
    })

    it('should display raw stage name for unknown stages', () => {
      render(<Sidebar stage="custom_stage" progress={50} />)
      expect(screen.getByText('custom_stage')).toBeInTheDocument()
    })

    it('should display progress percentage', () => {
      render(<Sidebar stage="design" progress={72} />)
      expect(screen.getByText('72%')).toBeInTheDocument()
    })

    it('should render the progress bar fill with correct width', () => {
      const { container } = render(<Sidebar stage="design" progress={60} />)
      const fill = container.querySelector('.sidebar__bar-fill')
      expect(fill).toHaveStyle({ width: '60%' })
    })

    it('should display all known stage labels correctly', () => {
      const stages: Record<string, string> = {
        strategy: 'Стратегия',
        design: 'Дизайн',
        domain: 'Домен',
        generate: 'Генерация',
        payment: 'Оплата',
        deploy: 'Запуск',
      }

      for (const [key, label] of Object.entries(stages)) {
        const { unmount } = render(<Sidebar stage={key} progress={0} />)
        expect(screen.getByText(label)).toBeInTheDocument()
        unmount()
      }
    })
  })

  describe('Edge Cases', () => {
    it('should handle 0% progress', () => {
      const { container } = render(<Sidebar stage="strategy" progress={0} />)
      expect(screen.getByText('0%')).toBeInTheDocument()
      const fill = container.querySelector('.sidebar__bar-fill')
      expect(fill).toHaveStyle({ width: '0%' })
    })

    it('should handle 100% progress', () => {
      const { container } = render(<Sidebar stage="deploy" progress={100} />)
      expect(screen.getByText('100%')).toBeInTheDocument()
      const fill = container.querySelector('.sidebar__bar-fill')
      expect(fill).toHaveStyle({ width: '100%' })
    })

    it('should render decorative glow element', () => {
      const { container } = render(<Sidebar {...defaultProps} />)
      const glow = container.querySelector('.sidebar__glow')
      expect(glow).toBeInTheDocument()
      expect(glow).toHaveAttribute('aria-hidden', 'true')
    })
  })
})
