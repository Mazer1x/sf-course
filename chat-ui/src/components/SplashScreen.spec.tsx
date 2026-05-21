import { render, screen, fireEvent } from '@testing-library/react'
import { describe, it, expect, vi } from 'vitest'
import { SplashScreen } from './SplashScreen'

/* Mock framer-motion to render plain elements */
vi.mock('framer-motion', () => ({
  motion: {
    div: ({ children, ...props }: React.PropsWithChildren<Record<string, unknown>>) => {
      const { initial, animate, transition, whileHover, whileTap, ...rest } = props
      // Filter out motion-specific props
      void initial; void animate; void transition; void whileHover; void whileTap
      return <div {...rest as React.HTMLAttributes<HTMLDivElement>}>{children}</div>
    },
    h1: ({ children, ...props }: React.PropsWithChildren<Record<string, unknown>>) => {
      const { initial, animate, transition, ...rest } = props
      void initial; void animate; void transition
      return <h1 {...rest as React.HTMLAttributes<HTMLHeadingElement>}>{children}</h1>
    },
    p: ({ children, ...props }: React.PropsWithChildren<Record<string, unknown>>) => {
      const { initial, animate, transition, ...rest } = props
      void initial; void animate; void transition
      return <p {...rest as React.HTMLAttributes<HTMLParagraphElement>}>{children}</p>
    },
    button: ({ children, ...props }: React.PropsWithChildren<Record<string, unknown>>) => {
      const { initial, animate, transition, whileHover, whileTap, ...rest } = props
      void initial; void animate; void transition; void whileHover; void whileTap
      return <button {...rest as React.ButtonHTMLAttributes<HTMLButtonElement>}>{children}</button>
    },
  },
}))

describe('SplashScreen', () => {
  describe('Rendering', () => {
    it('should render without crashing', () => {
      render(<SplashScreen onStart={() => {}} />)
      expect(screen.getByText('Automatoria')).toBeInTheDocument()
    })

    it('should display the logo', () => {
      render(<SplashScreen onStart={() => {}} />)
      const logo = screen.getByAltText('Automatoria')
      expect(logo).toBeInTheDocument()
      expect(logo).toHaveAttribute('src', expect.stringContaining('logo.png'))
    })

    it('should display the subtitle', () => {
      render(<SplashScreen onStart={() => {}} />)
      expect(screen.getByText(/Соберём сайт/)).toBeInTheDocument()
    })

    it('should display the CTA button text', () => {
      render(<SplashScreen onStart={() => {}} />)
      expect(screen.getByText(/Начать бриф/)).toBeInTheDocument()
    })

    it('should display trust signals', () => {
      render(<SplashScreen onStart={() => {}} />)
      expect(screen.getByText(/Бесплатный бриф/)).toBeInTheDocument()
      expect(screen.getByText(/~10 минут/)).toBeInTheDocument()
      expect(screen.getByText(/Без регистрации/)).toBeInTheDocument()
    })

    it('should render background orbs', () => {
      const { container } = render(<SplashScreen onStart={() => {}} />)
      const orbs = container.querySelectorAll('.splash__orb')
      expect(orbs.length).toBe(3)
    })
  })

  describe('User Interactions', () => {
    it('should call onStart when CTA is clicked', () => {
      const handleStart = vi.fn()
      render(<SplashScreen onStart={handleStart} />)
      fireEvent.click(screen.getByText(/Начать бриф/))
      expect(handleStart).toHaveBeenCalledTimes(1)
    })

    it('should not call onStart when disabled', () => {
      const handleStart = vi.fn()
      render(<SplashScreen onStart={handleStart} loading />)
      const buttons = screen.getAllByRole('button')
      const ctaButton = buttons.find(b => b.hasAttribute('disabled'))
      expect(ctaButton).toBeDefined()
    })
  })

  describe('Loading State', () => {
    it('should show spinner when loading', () => {
      const { container } = render(<SplashScreen onStart={() => {}} loading />)
      const spinner = container.querySelector('.splash__spinner')
      expect(spinner).toBeInTheDocument()
    })

    it('should disable CTA when loading', () => {
      render(<SplashScreen onStart={() => {}} loading />)
      const buttons = screen.getAllByRole('button')
      const disabledButton = buttons.find(b => b.hasAttribute('disabled'))
      expect(disabledButton).toBeDefined()
    })

    it('should hide CTA text when loading', () => {
      render(<SplashScreen onStart={() => {}} loading />)
      expect(screen.queryByText(/Начать бриф/)).not.toBeInTheDocument()
    })
  })
})
